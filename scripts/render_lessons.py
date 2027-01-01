#!/usr/bin/env python3
"""Render lessons 19-28: audio cards, pro video, motion video, posters, manifest.

Runs locally and in GitHub Actions. TTS: edge-tts (ar-SA-HamedNeural) with
Google Translate TTS fallback. Slides rendered with PIL (Cairo font).
"""
import asyncio, hashlib, json, os, re, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if (ROOT / "content").is_dir():
    REPO = ROOT
elif (ROOT.parent / "content").is_dir():
    REPO = ROOT.parent
elif (ROOT / "repo" / "content").is_dir():
    REPO = ROOT / "repo"
else:
    REPO = ROOT.parent
CONTENT = REPO / "content"
BASE = "https://raw.githubusercontent.com/nooralhakami/noor-ai-code-course-releases/main/content"
LESSONS = list(range(19, 29))
W, H = 1280, 720
NAVY = (13, 27, 62); INDIGO = (49, 46, 129); SKY = (56, 189, 248)
VIOLET = (167, 139, 250); WHITE = (248, 250, 252); MUTED = (191, 219, 254)
CARD = (23, 37, 84); CODEBG = (10, 15, 35); GREEN = (52, 211, 153)

def find_font(names):
    import glob
    for pat in names:
        for base in [os.path.expanduser("~/.local/share/fonts"), "/usr/share/fonts"]:
            hits = sorted(glob.glob(f"{base}/**/{pat}", recursive=True))
            if hits:
                return hits[0]
    return None

FONT = os.environ.get("FONT_PATH") or find_font(["Cairo*.ttf", "NotoKufiArabic*.ttf", "NotoSansArabic*.ttf", "DejaVuSans.ttf"])
MONO = find_font(["DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"]) or FONT
print("font:", FONT, "mono:", MONO, flush=True)

from PIL import Image, ImageDraw, ImageFont

def font(size):
    return ImageFont.truetype(FONT, size)

def sha256(p: Path):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def run(cmd):
    print("+", " ".join(str(c)[:120] for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True)

def duration(p: Path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "csv=p=0", str(p)])
    return float(out.strip())

# ---------- TTS ----------
async def edge_tts_save(text, out: Path):
    import edge_tts, ssl
    # Behind the egress MITM proxy, aiohttp needs the proxy + its CA bundle;
    # edge-tts hardcodes its own SSL context, so patch it when env provides one.
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    cafile = os.environ.get("SSL_CERT_FILE")
    if proxy and cafile and os.path.exists(cafile):
        import edge_tts.communicate as _ec
        _ec.SSL_CTX = ssl.create_default_context(cafile=cafile)
    comm = edge_tts.Communicate(text, "ar-SA-HamedNeural", rate="+15%",
                                proxy=proxy, boundary="WordBoundary")
    timings, audio = [], bytearray()
    async for ch in comm.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            start = ch["offset"] // 10000
            timings.append({"word": ch["text"], "startMs": int(start),
                            "endMs": int(start + ch["duration"] // 10000)})
    if not audio:
        raise RuntimeError("edge-tts: no audio")
    out.write_bytes(bytes(audio))
    # fill char offsets by searching words in text sequentially
    pos = 0
    for t in timings:
        i = text.find(t["word"], pos)
        if i < 0:
            i = pos
        t["startChar"] = i; t["endChar"] = i + len(t["word"]); pos = t["endChar"]
    return timings, "tts_boundary"

def google_tts_save(text, out: Path):
    # split into <=180 char chunks on sentence/space boundaries
    chunks, cur = [], ""
    for part in re.split(r"(?<=[.!؟?؛])\s+", text):
        while len(part) > 180:
            cut = part.rfind(" ", 0, 180)
            if cut <= 0: cut = 180
            if cur: chunks.append(cur); cur = ""
            chunks.append(part[:cut]); part = part[cut:].strip()
        if len(cur) + len(part) + 1 > 180 and cur:
            chunks.append(cur); cur = part
        else:
            cur = (cur + " " + part).strip()
    if cur: chunks.append(cur)
    data = bytearray()
    for c in chunks:
        q = urllib.parse.quote(c)
        url = f"https://translate.google.com/translate_tts?ie=UTF-8&q={q}&tl=ar&client=tw-ob"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        last = None
        for attempt in range(4):
            try:
                data += urllib.request.urlopen(req, timeout=30).read(); break
            except Exception as e:
                last = e; print("google tts retry", attempt, e, flush=True)
        else:
            raise last
    if not data:
        raise RuntimeError("google tts: no audio")
    out.write_bytes(bytes(data))
    return None, "estimated"

def tts(text, out: Path):
    text = re.sub(r"`([^`]*)`", r"\1", text).strip()
    out.parent.mkdir(parents=True, exist_ok=True)
    # Neural voice only (Noor rejected the slow Google fallback 2026-12-31):
    # retry edge-tts, never fall back to Google Translate TTS.
    last = None
    for attempt in range(4):
        try:
            timings, src = asyncio.run(edge_tts_save(text, out))
            break
        except Exception as e:
            last = e
            print(f"edge-tts retry {attempt}:", e, flush=True)
    else:
        raise RuntimeError(f"edge-tts failed after retries: {last}")
    dur_ms = int(duration(out) * 1000)
    if timings is None:
        words = text.split()
        total = sum(len(w) + 1 for w in words) or 1
        timings, pos, tpos = [], 0, 0
        for w in words:
            span = int(dur_ms * (len(w) + 1) / total)
            timings.append({"word": w, "startMs": tpos, "endMs": tpos + span,
                            "startChar": pos, "endChar": pos + len(w)})
            pos += len(w) + 1; tpos += span
    return {"durationMs": dur_ms, "timingSource": src, "wordTimings": timings}

# ---------- Slides ----------
def bg():
    im = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=(int(NAVY[0] + (INDIGO[0]-NAVY[0])*t),
               int(NAVY[1] + (INDIGO[1]-NAVY[1])*t), int(NAVY[2] + (INDIGO[2]-NAVY[2])*t)))
    for (x, y, r, c) in [(1150, 80, 190, (56,189,248,36)), (90, 650, 230, (167,139,250,30)),
                         (640, 720, 300, (37,99,235,26))]:
        d.ellipse([x-r, y-r, x+r, y+r], fill=c)
    return im

def wrap(draw, text, fnt, max_w):
    text = " ".join(text.split())
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def rtl(draw, xy, text, fnt, fill=WHITE, anchor="ra"):
    draw.text(xy, text, font=fnt, fill=fill, anchor=anchor, direction="rtl", language="ar")

def rtl_block(draw, x_right, y, text, fnt, max_w, fill=WHITE, lh=None, max_lines=8):
    lh = lh or int(fnt.size * 1.55)
    lines = wrap(draw, text, fnt, max_w)[:max_lines]
    for ln in lines:
        rtl(draw, (x_right, y), ln, fnt, fill)
        y += lh
    return y

def header(draw, lesson, kicker):
    draw.rounded_rectangle([880, 34, 1216, 84], 25, fill=(37, 99, 235))
    rtl(draw, (1196, 59), lesson["badge"], font(26), WHITE, "rm")
    rtl(draw, (1216, 104), kicker, font(24), SKY)
    draw.rounded_rectangle([64, 40, 300, 84], 22, outline=SKY, width=2)
    draw.text((182, 62), "كورس الكود", font=font(24), fill=MUTED, anchor="mm",
              direction="rtl", language="ar")

def footer(draw, lesson, idx, total):
    draw.rounded_rectangle([64, 656, 1216, 664], 4, fill=(51, 65, 120))
    draw.rounded_rectangle([64, 656, 64 + int(1152 * (idx + 1) / total), 664], 4, fill=SKY)
    rtl(draw, (1216, 692), f"{lesson['title']}", font(20), MUTED, "rm")

def badge_source(draw, lesson):
    src = lesson["video"].get("sources", [{}])[0]
    name = src.get("channel", "المصدر")
    draw.rounded_rectangle([64, 596, 470, 652], 16, fill=(2, 6, 23))
    draw.rounded_rectangle([64, 596, 470, 652], 16, outline=SKY, width=2)
    draw.text((92, 624), "المصدر:", font=font(22), fill=SKY, anchor="lm",
              direction="rtl", language="ar")
    draw.text((452, 624), name, font=font(24), fill=WHITE, anchor="rm")

def slide_title(lesson, idx, total):
    im = bg(); d = ImageDraw.Draw(im, "RGBA"); header(d, lesson, lesson["stageTitle"])
    y = rtl_block(d, 1216, 190, lesson["title"], font(52), 1120, WHITE, 80, 3)
    y = rtl_block(d, 1216, y + 18, lesson["subtitle"], font(32), 1000, MUTED, 52, 3)
    d.rounded_rectangle([880, y + 34, 1216, y + 92], 29, fill=SKY)
    rtl(d, (1048, y + 63), "ابدأ الدرس", font(30), NAVY, "mm")
    footer(d, lesson, idx, total)
    return im

def slide_text(lesson, title, paras, idx, total, kicker="الشرح"):
    im = bg(); d = ImageDraw.Draw(im, "RGBA"); header(d, lesson, kicker)
    y = rtl_block(d, 1216, 150, title, font(42), 1150, WHITE, 64, 2)
    d.rounded_rectangle([64, y + 14, 1216, 640], 28, fill=CARD)
    yy = y + 44
    for p in paras:
        yy = rtl_block(d, 1160, yy, p, font(30), 1040, WHITE, 50, 5) + 18
        if yy > 560: break
    footer(d, lesson, idx, total)
    return im

def slide_flow(lesson, section, idx, total):
    im = bg(); d = ImageDraw.Draw(im, "RGBA"); header(d, lesson, "خريطة الدرس")
    rtl_block(d, 1216, 150, section["title"], font(40), 1150, WHITE, 60, 2)
    stages = section["stages"][:4]
    bw, gap, x0, y0 = 262, 26, 64, 300
    for i, st in enumerate(stages):
        x = x0 + (3 - i) * (bw + gap)  # RTL order right to left
        d.rounded_rectangle([x, y0, x + bw, y0 + 270], 26, fill=CARD, outline=SKY, width=2)
        d.ellipse([x + bw - 74, y0 + 22, x + bw - 22, y0 + 74], fill=SKY)
        d.text((x + bw - 48, y0 + 48), str(st["number"]), font=font(30), fill=NAVY, anchor="mm")
        rtl_block(d, x + bw - 22, y0 + 92, st["titleAr"], font(30), bw - 40, WHITE, 44, 2)
        d.text((x + 22, y0 + 168), st["titleEn"][:26], font=ImageFont.truetype(MONO, 20),
               fill=VIOLET, anchor="la")
        rtl_block(d, x + bw - 22, y0 + 200, st["shortDescription"], font(22), bw - 40, MUTED, 34, 2)
        if i < 3:
            ax = x - gap + 2
            d.polygon([(ax, y0 + 122), (ax - 20, y0 + 135), (ax, y0 + 148)], fill=SKY)
    footer(d, lesson, idx, total)
    return im

def slide_code(lesson, section, idx, total):
    im = bg(); d = ImageDraw.Draw(im, "RGBA"); header(d, lesson, "قراءة الكود سطرًا بسطر")
    rtl_block(d, 1216, 146, section["title"], font(38), 1150, WHITE, 56, 2)
    d.rounded_rectangle([64, 238, 1216, 640], 24, fill=CODEBG, outline=(51, 65, 120), width=2)
    for i, c in enumerate([(248,113,113), (251,191,36), (52,211,153)]):
        d.ellipse([92 + i*34, 258, 114 + i*34, 280], fill=c)
    d.text((1180, 269), section.get("language", "code"), font=ImageFont.truetype(MONO, 20),
           fill=MUTED, anchor="rm")
    y = 300
    mono = ImageFont.truetype(MONO, 25)
    for ln in section["lines"][:6]:
        code = " ".join(ln["code"].split())
        if d.textlength(code, font=mono) > 610:
            code = code[:44] + "…"
        d.text((96, y), code, font=mono, fill=(125, 211, 252), anchor="la")
        rtl_block(d, 1160, y - 4, ln["explanation"], font(21), 430, MUTED, 30, 2)
        y += 56
        if y > 600: break
    footer(d, lesson, idx, total)
    return im

def slide_steps(lesson, section, idx, total):
    im = bg(); d = ImageDraw.Draw(im, "RGBA"); header(d, lesson, "خريطة المراجعة")
    rtl_block(d, 1216, 146, section["title"], font(40), 1150, WHITE, 60, 2)
    y = 248
    for st in section["steps"][:4]:
        d.rounded_rectangle([64, y, 1216, y + 84], 20, fill=CARD)
        d.ellipse([1136, y + 16, 1188, y + 68], fill=VIOLET)
        d.text((1162, y + 42), str(st["number"]), font=font(28), fill=NAVY, anchor="mm")
        rtl(d, (1112, y + 12), st["stageName"], font(29), WHITE)
        rtl_block(d, 1112, y + 48, st["description"], font(22), 980, MUTED, 32, 1)
        y += 98
    footer(d, lesson, idx, total)
    return im

# ---------- Video assembly ----------
def segment_video(img: Path, audio: Path, out: Path, badge_img=None, zoom=False):
    dur = duration(audio) + 0.35
    inputs = ["-loop", "1", "-t", f"{dur:.2f}", "-i", str(img)]
    filt = "[0:v]fps=30,format=yuv420p"
    if zoom:
        filt += (f",scale=1408:792,zoompan=z='min(zoom+0.0006,1.08)':d={int(dur*30)}"
                 f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1280x720:fps=30")
    if badge_img:
        inputs += ["-loop", "1", "-t", "3", "-i", str(badge_img), "-i", str(audio)]
        filt = ("[0:v]fps=30,format=yuv420p[base];[1:v]fps=30,format=yuv420p[b];"
                "[base][b]overlay=0:0:enable='lt(t,3)'[v]")
        amap = "2:a"
    else:
        inputs += ["-i", str(audio)]
        filt += "[v]"; amap = "1:a"
    run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", filt,
         "-map", "[v]", "-map", amap, "-t", f"{dur:.2f}",
         "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-r", "30",
         "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
         "-af", "apad=pad_dur=0.35", str(out)])
    return dur

def concat_videos(parts, out: Path, target=None):
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    tmp = out.with_name(out.stem + "-raw.mp4")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
         "-c", "copy", str(tmp)])
    dur = duration(tmp)
    vf, af = [], ["loudnorm=I=-16:TP=-1.5:LRA=11"]
    if target and not (target[0] <= dur <= target[1]):
        factor = dur / ((target[0] + target[1]) / 2)
        factor = max(0.82, min(1.22, factor))
        vf.append(f"setpts=PTS/{factor:.4f}")
        af.insert(0, f"atempo={factor:.4f}")
        print(f"adjust {out.name}: {dur:.1f}s factor {factor:.3f}", flush=True)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(tmp)]
    if vf: cmd += ["-vf", ",".join(vf)]
    cmd += ["-af", ",".join(af), "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", str(out)]
    run(cmd)
    tmp.unlink(missing_ok=True); lst.unlink(missing_ok=True)
    return duration(out)

def cards_for(lesson):
    s = lesson["sections"]
    cards = [("goal", lesson["goal"])]
    for i, p in enumerate(s[0]["paragraphs"]): cards.append((f"s0-p{i}", p))
    for i, p in enumerate(s[2]["paragraphs"]): cards.append((f"s2-p{i}", p))
    for si in (3, 4):
        for i, ln in enumerate(s[si]["lines"]): cards.append((f"s{si}-code{i}", ln["explanation"]))
        cards.append((f"s{si}-note", s[si]["note"]))
    for i, st in enumerate(s[5]["steps"]): cards.append((f"s5-step{i}", st["description"]))
    cards.append(("s5-note", s[5]["note"]))
    for i, p in enumerate(s[6]["paragraphs"]): cards.append((f"s6-p{i}", p))
    return cards

def render_lesson(n, work: Path):
    lid = f"lesson-{n:02d}"
    path = CONTENT / "lessons" / f"{lid}.json"
    lesson = json.loads(path.read_text(encoding="utf-8"))
    pro = CONTENT / "videos-pro" / f"{lid}.mp4"
    motion = CONTENT / "videos" / f"{lid}.mp4"
    if pro.exists() and motion.exists() and lesson.get("audioCards") and not os.environ.get("FORCE"):
        print(lid, "already rendered, skip", flush=True)
        return lesson
    wdir = work / lid; wdir.mkdir(parents=True, exist_ok=True)
    # audio cards
    audio_dir = CONTENT / "audio" / lid
    card_audio, audio_cards = {}, []
    for cid, text in cards_for(lesson):
        mp3 = audio_dir / f"{cid}.mp3"
        if mp3.exists() and mp3.stat().st_size > 1000 and os.environ.get("REUSE_AUDIO"):
            dur_ms = int(duration(mp3) * 1000)
            words = re.sub(r"`([^`]*)`", r"\1", text).split()
            total = sum(len(w) + 1 for w in words) or 1
            timings, pos, tpos = [], 0, 0
            for w in words:
                span = int(dur_ms * (len(w) + 1) / total)
                timings.append({"word": w, "startMs": tpos, "endMs": tpos + span,
                                "startChar": pos, "endChar": pos + len(w)})
                pos += len(w) + 1; tpos += span
            meta = {"durationMs": dur_ms, "timingSource": "estimated", "wordTimings": timings}
        else:
            meta = tts(text, mp3)
        card_audio[cid] = mp3
        audio_cards.append({"cardId": cid, "url": f"{BASE}/audio/{lid}/{cid}.mp3",
            "sha256": sha256(mp3), "sizeBytes": mp3.stat().st_size, **meta})
        print(lid, cid, meta["durationMs"], flush=True)
    lesson["audioCards"] = audio_cards
    s = lesson["sections"]
    # pro narration: concise spoken summary (full text stays in app cards)
    def trunc(text, limit):
        text = re.sub(r"`([^`]*)`", r"\1", " ".join(text.split()))
        if len(text) <= limit: return text
        cut = text[:limit]
        for sep in (". ", "؛ ", "، "):
            i = cut.rfind(sep)
            if i > limit * 0.55: return cut[:i + 1]
        return cut.rsplit(" ", 1)[0] + "."
    card_chars = sum(len(t) for _, t in cards_for(lesson))
    card_secs = sum(c["durationMs"] for c in audio_cards) / 1000
    speed = card_chars / card_secs if card_secs else 10  # chars per second
    scale = max(0.62, min(1.5, (232 * speed) / 2350))
    print(lid, "tts speed", round(speed, 2), "chars/s scale", round(scale, 2), flush=True)
    L = lambda x: int(x * scale)
    seg_texts = [
        f"{lesson['title']}. {trunc(lesson['goal'], L(240))}",
        " ".join(f"{st['titleAr']}: {trunc(st['shortDescription'], L(70))}" for st in s[1]["stages"]),
        trunc(s[2]["paragraphs"][0], L(340)),
        trunc(s[2]["paragraphs"][1], L(340)),
        trunc(s[3]["intro"], L(90)) + " " + " ".join(trunc(l["explanation"], L(75)) for l in s[3]["lines"]),
        trunc(s[4]["intro"], L(90)) + " " + " ".join(trunc(l["explanation"], L(75)) for l in s[4]["lines"]),
        " ".join(f"{st['stageName']}. {trunc(st['description'], L(85))}" for st in s[5]["steps"]),
        trunc(s[6]["paragraphs"][0], L(340)),
    ]
    print(lid, "narration chars", [len(t) for t in seg_texts], sum(len(t) for t in seg_texts), flush=True)
    audios = []
    for i, t in enumerate(seg_texts):
        mp3 = wdir / f"narr-{i}.mp3"; tts(t, mp3); audios.append(mp3)
    print(lid, "narration est", round(sum(duration(a) for a in audios), 1), flush=True)
    total = 8
    imgs = [
        slide_title(lesson, 0, total),
        slide_flow(lesson, s[1], 1, total),
        slide_text(lesson, s[2]["title"], [s[2]["paragraphs"][0]], 2, total),
        slide_text(lesson, s[2]["title"], [s[2]["paragraphs"][1]], 3, total),
        slide_code(lesson, s[3], 4, total),
        slide_code(lesson, s[4], 5, total),
        slide_steps(lesson, s[5], 6, total),
        slide_text(lesson, "ملخص الدرس", [s[6]["paragraphs"][0]], 7, total, "الخلاصة"),
    ]
    parts = []
    for i, (im, au) in enumerate(zip(imgs, audios)):
        img_p = wdir / f"pro-{i}.png"; im.save(img_p)
        badge_p = None
        if i > 0:
            bim = im.copy(); badge_source(ImageDraw.Draw(bim, "RGBA"), lesson)
            badge_p = wdir / f"pro-{i}-badge.png"; bim.save(badge_p)
        part = wdir / f"pro-part{i}.mp4"
        segment_video(img_p, au, part, badge_p)
        parts.append(part)
    pro.parent.mkdir(parents=True, exist_ok=True)
    pro_dur = concat_videos(parts, pro, target=(200, 260))
    # motion v2 (AI Motion Director design; pro video untouched)
    from motion_v2 import render_motion
    motion.parent.mkdir(parents=True, exist_ok=True)
    motion_dur, motion_poster = render_motion(lesson, wdir, motion, tts, duration, FONT, MONO, wrap, rtl, speed=10.5)
    # posters
    poster_pro = CONTENT / "videos-pro" / f"{lid}-poster.jpg"
    poster_mo = CONTENT / "videos" / f"{lid}-poster.jpg"
    imgs[0].save(poster_pro, quality=88)
    (motion_poster or imgs[0]).save(poster_mo, quality=88)
    # fill lesson video fields
    src_names = lesson["video"].get("channelName", "")
    lesson["video"] = {**lesson["video"],
        "url": f"{BASE}/videos-pro/{lid}.mp4", "sha256": sha256(pro),
        "sizeBytes": pro.stat().st_size, "durationSeconds": int(round(pro_dur)),
        "posterUrl": f"{BASE}/videos-pro/{lid}-poster.jpg",
        "note": (f"فيديو الدرس الاحترافي المجمّع ({int(round(pro_dur))} ثانية، 1280×720 HD، 30fps، "
                 f"صوت عربي عصبي موحّد المستوى، مقاطع تعليمية منظّمة مع شارات المصادر 3 ثوانٍ "
                 f"وشرح الكود سطرًا بسطر وخريطة المراجعة)، ويتوفر بجانبه فيديو الموشن المختصر في motion_video.")}
    lesson["motion_video"] = {**lesson["motion_video"],
        "url": f"{BASE}/videos/{lid}.mp4", "sha256": sha256(motion),
        "sizeBytes": motion.stat().st_size, "durationSeconds": int(round(motion_dur)),
        "posterUrl": f"{BASE}/videos/{lid}-poster.jpg"}
    path.write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(lid, "pro", round(pro_dur, 1), pro.stat().st_size,
          "motion", round(motion_dur, 1), motion.stat().st_size, flush=True)
    return lesson

def update_manifest(lessons):
    mpath = CONTENT / "manifest.json"
    m = json.loads(mpath.read_text(encoding="utf-8"))
    by_id = {l["id"]: l for l in m["lessons"]}
    for lesson in lessons:
        lid = lesson["id"]
        p = CONTENT / "lessons" / f"{lid}.json"
        entry = {"id": lid, "order": lesson["order"], "stageNumber": lesson["stageNumber"],
            "stageTitle": lesson["stageTitle"], "title": lesson["title"],
            "subtitle": lesson["subtitle"], "updatedAt": lesson["updatedAt"],
            "url": f"{BASE}/lessons/{lid}.json", "sha256": sha256(p),
            "sizeBytes": p.stat().st_size,
            "videoSizeBytes": lesson["video"]["sizeBytes"],
            "video": {k: lesson["video"][k] for k in
                      ("url", "sha256", "sizeBytes", "durationSeconds", "posterUrl")},
            "motion_video": {k: lesson["motion_video"][k] for k in
                             ("url", "sha256", "sizeBytes", "durationSeconds", "posterUrl")}}
        by_id[lid] = entry
    m["lessons"] = [by_id[k] for k in sorted(by_id, key=lambda x: by_id[x]["order"])]
    m["contentVersion"] = 17
    m["updatedAt"] = "2026-12-31"
    mpath.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("manifest", m["contentVersion"], len(m["lessons"]), flush=True)

def motion_only(n, work):
    lid = f"lesson-{n:02d}"
    path = CONTENT / "lessons" / f"{lid}.json"
    lesson = json.loads(path.read_text(encoding="utf-8"))
    wdir = work / lid; wdir.mkdir(parents=True, exist_ok=True)
    from motion_v2 import render_motion
    motion = CONTENT / "videos" / f"{lid}.mp4"
    motion.parent.mkdir(parents=True, exist_ok=True)
    dur, poster = render_motion(lesson, wdir, motion, tts, duration, FONT, MONO, wrap, rtl, speed=10.5)
    poster_path = CONTENT / "videos" / f"{lid}-poster.jpg"
    if poster is not None:
        poster.save(poster_path, quality=88)
    lesson["motion_video"] = {**lesson["motion_video"],
        "url": f"{BASE}/videos/{lid}.mp4", "sha256": sha256(motion),
        "sizeBytes": motion.stat().st_size, "durationSeconds": int(round(dur)),
        "posterUrl": f"{BASE}/videos/{lid}-poster.jpg"}
    path.write_text(json.dumps(lesson, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(lid, "motion-only", round(dur, 1), motion.stat().st_size, flush=True)
    return lesson

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--motion-only":
        work = Path(os.environ.get("RENDER_WORK", "/tmp/render-lessons"))
        work.mkdir(parents=True, exist_ok=True)
        for n in [int(x) for x in sys.argv[2:]]:
            motion_only(n, work)
        return
    only = [int(x) for x in sys.argv[1:]] or LESSONS
    work = Path(os.environ.get("RENDER_WORK", "/tmp/render-lessons"))
    work.mkdir(parents=True, exist_ok=True)
    lessons = [render_lesson(n, work) for n in only]
    if set(only) == set(LESSONS):
        update_manifest(lessons)

if __name__ == "__main__":
    main()
