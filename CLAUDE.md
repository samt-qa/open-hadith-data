# تعليمات الوكلاء

- **الرد على المالك بالعربية دائمًا.**
- **لا تعديل بلا ملف md:** كل تعديل على نص أو تشكيل يُسجَّل في `Docs/changes/`. اقرأ `Docs/changes/README.md` أولًا، ففيه القاعدة وقائمة ما تغيّر. ولا يُحذف ملف md قديم.
- **حروف النص لا تتغير إلا بموافقة المالك،** وبقيد في `decisions/source-fixes.json`. لا يُعدَّل `base/` ولا `sources/` ولا `text/` باليد.
- **لا يُكتب نص حديث من الذاكرة.** والآيات من المصحف وحده (`scripts/quran_verses.py`).
- اصطلاح التشكيل: `Docs/vowels-convention.md`. وخطته: `Docs/tashkeel-plan.md`.
- بطاقة الراوي نُفّذت: `external/narrator-cards.jsonl.gz`، يبنيها `scripts/narrator_cards.py`. أعد بناءها بعد أي تغيير في معاجم الرواة أو القاعدة الخارجية، ثم احفظها وارفعها من داخل `external/`. وسجلها `Docs/changes/2026-12-25-narrator-cards.md`.
- **`external/` مستودع git خاص مستقل** داخل هذا المجلد، ومتجاهَل في `.gitignore`. لا يُضاف إلى هذا المستودع العام، ولا تُنشر `external.zip` مع الإصدارات. السجل: `Docs/changes/2027-01-02-external-private.md`.
- بيانات الناشر وسنة النشر وحقوق كل طبعة في `PROVENANCE.md`: نُفّذت بحسب المتوفر، والناقص في `Docs/changes/2026-12-24-editions-rights.md`. وخطتها: `Docs/editions-rights-plan.md`.
- شغّل `python -I`، وقبل كل commit يمسّ السكربتات أو النص شغّل `make test`.
