# تعليمات الوكلاء

- **الرد على المالك بالعربية دائمًا.**
- **لا تعديل بلا ملف md:** كل تعديل على نص أو تشكيل يُسجَّل في `Docs/changes/`. اقرأ `Docs/changes/README.md` أولًا، ففيه القاعدة وقائمة ما تغيّر. ولا يُحذف ملف md قديم.
- **حروف النص لا تتغير إلا بموافقة المالك،** وبقيد في `decisions/source-fixes.json`. لا يُعدَّل `base/` ولا `sources/` ولا `text/` باليد.
- **لا يُكتب نص حديث من الذاكرة.** والآيات من المصحف وحده (`scripts/quran_verses.py`).
- اصطلاح التشكيل: `Docs/vowels-convention.md`. وخطته: `Docs/tashkeel-plan.md`.
- خطة مستقبلية لم تبدأ: بطاقة الراوي `Docs/narrator-card-plan.md`.
- خطة مستقبلية لم تبدأ: الناشر وسنة النشر وحقوق كل طبعة في `PROVENANCE.md`، متى توفرت: `Docs/editions-rights-plan.md`.
- شغّل `python -I`، وقبل كل commit يمسّ السكربتات أو النص شغّل `make test`.
