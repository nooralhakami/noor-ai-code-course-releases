# Motion v2 (AI Motion Director): brief->scenes, continuous motion, kinetic
# Arabic word-by-word captions synced to voice timings, 3D clay hero per
# lesson, sound design (synthesized pop/whoosh, ducked under voice), QA frames.
import base64, io, math, re, struct, subprocess, wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

try:
    from motion_heroes import HEROES
except Exception:
    HEROES = {}

CHARCOAL = (11, 16, 38); COBALT = (77, 107, 255); SKY2 = (56, 214, 255)
CORAL = (255, 107, 94); CREAM = (242, 238, 230); MUTED2 = (180, 195, 230)
YELLOW = (255, 210, 63)

def _hero_frames(order):
    h = HEROES.get(str(order))
    if not h:
        return []
    return [Image.open(io.BytesIO(base64.b64decode(f))).convert("RGBA") for f in h["frames"]]

def _trunc(text, limit):
    text = re.sub(r"\([^)]*[A-Za-z][^)]*\)", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", " ".join(text.split()))
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (". ", "؛ ", "، "):
        i = cut.rfind(sep)
        if i > limit * 0.55:
            return cut[:i + 1]
    return cut.rsplit(" ", 1)[0] + "."

def motion_scenes(lesson, scale=0.45):
    L=lambda x:int(x*scale)
    s = lesson["sections"]
    return [
        {"kicker": lesson["badge"], "headline": lesson["title"].split("(")[0].strip(),
         "chips": [lesson["stageTitle"]], "voice": lesson["title"].split("(")[0].strip() + ". " + _trunc(lesson["subtitle"], L(90))},
        {"kicker": "هدف الدرس", "headline": "ماذا ستتقن؟",
         "chips": [], "voice": _trunc(lesson["goal"], L(200))},
        {"kicker": "خريطة الدرس", "headline": "أربع خطوات مترابطة",
         "chips": [st["titleAr"] for st in s[1]["stages"]],
         "voice": "، ".join(_trunc(st["titleAr"], L(42)) for st in s[1]["stages"]) + "."},
        {"kicker": "عين مراجع AI", "headline": s[3]["title"],
         "chips": [_trunc(s[3]["lines"][0]["code"], 44)],
         "voice": _trunc(s[3]["note"], L(190))},
        {"kicker": "أخطاء شائعة", "headline": "احذر هذه الأخطاء",
         "chips": [st["stageName"] for st in s[5]["steps"]],
         "voice": "، ".join(_trunc(st["stageName"], L(48)) for st in s[5]["steps"]) + "."},
        {"kicker": "الخلاصة", "headline": "أكملت الدرس",
         "chips": [_trunc(s[5]["note"], 60)],
         "voice": _trunc(s[6]["paragraphs"][0], L(200))},
    ]

def _sfx_wav(path, scene_starts, total_dur):
    sr = 48000
    n = int(total_dur * sr)
    buf = [0.0] * n
    for st in scene_starts:
        # pop: short sine burst pitch drop; whoosh: filtered noise swell
        start = int(st * sr)
        for i in range(int(0.14 * sr)):
            t = i / sr
            idx = start + i
            if idx < n:
                buf[idx] += 0.20 * math.sin(2 * math.pi * (720 - 2600 * t) * t) * math.exp(-t * 26)
        import random
        rnd = random.Random(int(st * 1000))
        prev = 0.0
        for i in range(int(0.38 * sr)):
            t = i / sr
            idx = start + i
            if idx < n:
                white = rnd.uniform(-1, 1)
                prev = prev * 0.86 + white * 0.14
                env = math.sin(math.pi * min(1.0, t / 0.38)) ** 2
                buf[idx] += 0.10 * prev * env
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        frames = b"".join(struct.pack("<h", int(max(-1, min(1, v)) * 32767)) for v in buf)
        w.writeframes(frames)

def render_motion(lesson, wdir, out_mp4, tts_fn, duration_fn, font_path, mono_path, wrap_fn, rtl_fn, speed=7.0):
    W, H, FPS = 1280, 720, 30
    scale = max(0.34, min(0.85, (54 * speed) / 1050))
    print(f"motion2 speed {speed:.2f} scale {scale:.2f}", flush=True)
    scenes = motion_scenes(lesson, scale)
    heroes = _hero_frames(lesson["order"])
    # voice per scene with word timings
    voices = []
    for i, sc in enumerate(scenes):
        mp3 = wdir / f"motion2-voice{i}.mp3"
        meta = tts_fn(sc["voice"], mp3)
        sc["dur"] = max(3.2, meta["durationMs"] / 1000 + 0.45)
        sc["timings"] = meta["wordTimings"]
        voices.append(mp3)
    total = sum(sc["dur"] for sc in scenes)
    # scale to 45-70s window by trimming scene padding if needed (atempo later if out of range)
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc); acc += sc["dur"]
    print(f"motion2 scenes {[round(s['dur'],1) for s in scenes]} total {total:.1f}", flush=True)
    # voice concat with silence padding to scene durations
    voice_wav = wdir / "motion2-voice.wav"
    parts = []
    for i, (sc, mp3) in enumerate(zip(scenes, voices)):
        p = wdir / f"motion2-vp{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3),
                        "-af", f"aresample=48000,apad=whole_dur={sc['dur']:.2f}",
                        "-t", f"{sc['dur']:.2f}", str(p)], check=True)
        parts.append(p)
    lst = wdir / "motion2-voice.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c:a", "pcm_s16le", str(voice_wav)], check=True)
    sfx = wdir / "motion2-sfx.wav"
    _sfx_wav(sfx, starts, total)
    # fonts
    F = lambda size: ImageFont.truetype(font_path, size)
    mono = ImageFont.truetype(mono_path, 26)
    # static bg gradient
    bg = Image.new("RGB", (W, H), CHARCOAL)
    bd = ImageDraw.Draw(bg)
    for y in range(H):
        t = y / H
        bd.line([(0, y), (W, y)], fill=(int(11 + 22 * t), int(16 + 18 * t), int(38 + 52 * t)))
    # encode pipe
    silent = wdir / "motion2-silent.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    n_frames = int(total * FPS)
    poster = None
    for fi in range(n_frames):
        t = fi / FPS
        # current scene
        si = max(i for i, st in enumerate(starts) if st <= t)
        sc = scenes[si]; lt = t - starts[si]
        im = bg.copy(); d = ImageDraw.Draw(im, "RGBA")
        # continuous drifting orbs (never fully stops)
        for k, (ox, oy, r, col) in enumerate([(180, 120, 130, (56,214,255,34)),
                                              (1120, 600, 170, (77,107,255,40)),
                                              (640, 60, 90, (255,107,94,26))]):
            x = ox + 36 * math.sin(t * 0.35 + k * 2.1)
            y = oy + 26 * math.cos(t * 0.28 + k * 1.7)
            d.ellipse([x-r, y-r, x+r, y+r], fill=col)
        # dotted parallax grid drifting slowly
        off = int((t * 14) % 56)
        for gx in range(-56 + off, W, 56):
            for gy in range(40, H - 40, 56):
                d.ellipse([gx, gy, gx + 3, gy + 3], fill=(120, 150, 255, 46))
        # entry easing
        e = min(1.0, lt / 0.38); ease = 1 - (1 - e) ** 3
        hero_left = (si % 2 == 0)
        # hero with float frames + bob + spring scale
        if heroes:
            hf = heroes[int(t * 5) % len(heroes)]
            scale = (0.90 + 0.12 * ease) * (1 + 0.012 * math.sin(t * 2.2))
            hw = int(430 * scale); hh = int(hf.height * hw / hf.width)
            hero = hf.resize((hw, hh), Image.LANCZOS)
            hx = (70 if hero_left else W - 70 - hw) + int((1 - ease) * (-60 if hero_left else 60))
            hy = int(120 + 14 * math.sin(t * 1.9))
            # contact shadow
            sh = Image.new("RGBA", (hw, 60), (0, 0, 0, 0))
            ImageDraw.Draw(sh).ellipse([20, 8, hw - 20, 52], fill=(0, 0, 0, 110))
            im.paste(sh.filter(ImageFilter.GaussianBlur(10)), (hx, hy + hh - 26), sh)
            im.paste(hero, (hx, hy), hero)
        # text block opposite hero
        tx_right = 1210 if hero_left else 760
        tx_left = 560 if hero_left else 70
        max_w = tx_right - tx_left
        y = 96 + int((1 - ease) * 26)
        # kicker pill
        kf = F(25)
        kw = int(d.textlength(sc["kicker"], font=kf)) + 44
        d.rounded_rectangle([tx_right - kw, y, tx_right, y + 46], 23, fill=COBALT)
        rtl_fn(d, (tx_right - 22, y + 23), sc["kicker"], kf, CREAM, "rm")
        y += 74
        # headline (word build over first 0.8s)
        hf2 = F(54)
        lines = wrap_fn(d, sc["headline"], hf2, max_w)[:3]
        words_total = sum(len(l.split()) for l in lines) or 1
        shown = max(1, int(words_total * min(1.0, lt / 0.85)) + (1 if lt > 0.1 else 0))
        count = 0
        for ln in lines:
            ws = ln.split(); take = []
            for w in ws:
                count += 1
                if count <= shown:
                    take.append(w)
            if take:
                rtl_fn(d, (tx_right, y), " ".join(take), hf2, CREAM, "ra")
            y += 76
        y += 8
        # chips build sequentially
        for ci, chip in enumerate(sc["chips"][:4]):
            appear = 0.55 + ci * max(0.5, (sc["dur"] - 1.2) / max(1, len(sc["chips"])))
            if lt < appear:
                continue
            ce = min(1.0, (lt - appear) / 0.32); ce = 1 - (1 - ce) ** 3
            is_code = bool(re.search(r"[A-Za-z_]{3,}.*[()=<>]", chip)) and ci == 0 and si == 3
            cf = mono if is_code else F(29)
            label = chip if is_code else chip
            tw = int(d.textlength(label, font=cf)) + 56
            tw = min(tw, max_w)
            cx1 = tx_right - tw + int((1 - ce) * 50)
            d.rounded_rectangle([cx1, y, tx_right, y + 54], 18,
                                fill=(23, 32, 72, int(235 * ce)), outline=SKY2, width=2)
            d.ellipse([tx_right - 40, y + 17, tx_right - 20, y + 37], fill=CORAL if ci == 0 else SKY2)
            if is_code:
                d.text((cx1 + 20, y + 27), label[:38], font=cf, fill=(125, 211, 252), anchor="lm")
            else:
                while label and d.textlength(label, font=cf) > max_w - 76:
                    label = label.rsplit(" ", 1)[0]
                rtl_fn(d, (tx_right - 56, y + 27), label, cf, CREAM, "rm")
            y += 68
            if y > 520:
                break
        # kinetic caption: groups of 3 words, current word highlighted
        timings = sc["timings"]
        if timings:
            cur = 0
            for i, tm in enumerate(timings):
                if lt * 1000 >= tm["startMs"]:
                    cur = i
            g = cur // 3
            group = timings[g * 3:(g + 1) * 3]
            cap_f = F(40)
            # measure group width (RTL: first word rightmost)
            widths = [d.textlength(tm["word"], font=cap_f) for tm in group]
            total_w = sum(widths) + 22 * (len(group) - 1)
            x = (W + total_w) / 2
            d.rounded_rectangle([(W - total_w) / 2 - 34, 596, (W + total_w) / 2 + 34, 676],
                                26, fill=(5, 8, 24, 205))
            for j, tm in enumerate(group):
                idx = g * 3 + j
                col = SKY2 if idx == cur else (CREAM if idx < cur else (150, 165, 205))
                rtl_fn(d, (x, 636), tm["word"], cap_f, col, "rm")
                x -= widths[j] + 22
        # progress bar (continuous)
        d.rounded_rectangle([64, 34, 1216, 42], 4, fill=(51, 65, 120))
        d.rounded_rectangle([64, 34, 64 + int(1152 * t / total), 42], 4, fill=SKY2)
        # scene dots
        for i in range(len(scenes)):
            cx = 1216 - i * 34
            d.ellipse([cx - 8, 56, cx + 8, 72], fill=SKY2 if i == si else (90, 110, 170))
        if fi == int(1.2 * FPS):
            poster = im.copy()
        proc.stdin.write(im.tobytes())
    proc.stdin.close(); proc.wait()
    # mux voice + sfx (ducked), loudnorm, faststart; atempo if out of 45-70
    factor = 1.0
    if total > 70:
        factor = min(1.22, total / 62)
    elif total < 45:
        factor = max(0.82, total / 52)
    vf = f"setpts=PTS/{factor:.4f}" if factor != 1.0 else "null"
    af = (f"[1:a]volume=1.0[voice];[2:a]volume=0.55[sfx];"
          f"[voice][sfx]amix=inputs=2:duration=first:dropout_transition=0,"
          f"atempo={factor:.4f},loudnorm=I=-16:TP=-1.5:LRA=11[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(silent), "-i", str(voice_wav),
                    "-i", str(sfx), "-filter_complex", f"[0:v]{vf}[v];{af}",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "21", "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                    "-movflags", "+faststart", str(out_mp4)], check=True)
    silent.unlink(missing_ok=True)
    dur = duration_fn(out_mp4)
    print(f"motion2 done {dur:.1f}s {out_mp4.stat().st_size} bytes factor {factor:.3f}", flush=True)
    return dur, poster
