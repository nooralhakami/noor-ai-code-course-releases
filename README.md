# كورس الكود وAI — قناة الإصدارات والمحتوى الرسمية (`Releases & Content`)

مستودع **عام** مخصّص فقط لنشر ملفات APK الموقّعة وبيان التحديث التلقائي (`update.json`) و`SHA256SUMS` وفهرس الدروس والفيديوهات الخادمي (`content/`) لتطبيق `com.nooralhakami.aicodecourse` (لا يحتوي أي كود مصدري أو محتوى خاص).

## أحدث إصدار: `v1.4.0` (`versionCode: 5`)

- **التنزيل المباشر:** [noor-ai-code-course-v1.4.0.apk](https://raw.githubusercontent.com/nooralhakami/noor-ai-code-course-releases/main/releases/v1.4.0/noor-ai-code-course-v1.4.0.apk)
- **بيان التحديث التلقائي (`update.json`):** https://raw.githubusercontent.com/nooralhakami/noor-ai-code-course-releases/main/update.json
- **صفحة الإصدار:** https://github.com/nooralhakami/noor-ai-code-course-releases/releases/tag/v1.4.0
- **الحجم:** `1,501,267` بايت (`~1.43 MB`) · **أندرويد:** 8.0+ (`minSdk 26`, `targetSdk 35`)
- **APK `SHA-256`:** `7fa3d8f2d947b2b1a7f2124e43b43ce76074850058e5102d0df275b155880b2b`
- **بصمة شهادة التوقيع (`SHA-256` — مطابقة لـ `v1.0.0` و`v1.1.0` و`v1.2.0`):** `8B:A7:B5:98:56:BA:BA:71:77:14:D6:2C:55:93:2C:8D:5C:C3:F4:3A:40:47:55:26:E3:A3:4B:B0:D9:99:6E:FC`

## خادم المحتوى والفيديوهات (`content/` — `schemaVersion: 2` · `contentVersion: 7`)

- **فهرس الدروس (`manifest.json`):** https://raw.githubusercontent.com/nooralhakami/noor-ai-code-course-releases/main/content/manifest.json
- **الدروس المنشورة (`01–07` — مقاطع مقتطعة من المصدر فقط، تحديث دون APK):**
  - `lesson-01.json` — ما البرمجة؟ (3 مقاطع مقتطعة: Codezilla · Harvard CS50 · Anthropic)
  - `lesson-02.json` — أول قراءة فعلية لكود Python (3 مقاطع مقتطعة: Elzero Web School · Fireship · Harvard CS50)
  - `lesson-03.json` — المتغيرات وأنواع البيانات (3 مقاطع مقتطعة: Elzero Web School · Codezilla · Anthropic)
  - `lesson-04.json` — الشروط والقرارات `if / elif / else` (3 مقاطع مقتطعة: Elzero Web School · Harvard CS50 · Anthropic)
  - `lesson-05.json` — الحلقات والتكرار `while` (3 مقاطع مقتطعة: Elzero Web School · Harvard CS50 · Anthropic)
  - `lesson-06.json` — التحكم في المسار `break / continue / pass` (3 مقاطع مقتطعة: Elzero Web School · Codezilla · Anthropic)
  - `lesson-07.json` — الدوال والقيمة المرجعة `Functions & Return` (3 مقاطع مقتطعة: Elzero Web School · Fireship · Harvard CS50)

> لإضافة درس أو تعديل مقطع مستقبلًا: عدّل/أضف `content/lessons/lesson-XX.json` ثم حدّث بصمة `sha256` و`sizeBytes` وارفع `contentVersion` في `content/manifest.json` — دون الحاجة لتحديث APK (بعد تثبيت إصدار التطبيق الداعم `v1.5.0` لمرة واحدة).

## إصدارات سابقة

- `v1.4.0` (`versionCode: 5`): https://github.com/nooralhakami/noor-ai-code-course-releases/releases/tag/v1.4.0
- `v1.2.0` (`versionCode: 3`): https://github.com/nooralhakami/noor-ai-code-course-releases/releases/tag/v1.2.0
- `v1.1.0` (`versionCode: 2`): https://github.com/nooralhakami/noor-ai-code-course-releases/releases/tag/v1.1.0
- `v1.0.0` (`versionCode: 1`): https://github.com/nooralhakami/noor-ai-code-course-releases/releases/tag/v1.0.0
