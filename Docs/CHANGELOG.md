# سجل الإصدارات / Changelog

خلاصة كل إصدار. والتفصيل في [صفحة الإصدارات](https://github.com/samt-qa/open-hadith-data/releases)، وكل تعديل في [`changes/`](changes/README.md).
A summary of each release. Details are on the [releases page](https://github.com/samt-qa/open-hadith-data/releases) and, in Arabic, in [`changes/`](changes/README.md).

**المعرّفات تغيّرت في 0.3.1 و0.11.0 فقط / hadith ids changed in 0.3.1 and 0.11.0 only.**

| الإصدار / Release | التاريخ / Date | الأحاديث / Hadiths | الجديد | What is new |
|---|---|---:|---|---|
| [0.13.0][13] | 2026-12-30 | 256,051 | النص المشكول للكتب التسعة في `text_vowelled` | vowelled text of the Nine Books in `text_vowelled` |
| [0.12.2][122] | 2026-12-30 | 256,051 | أوجه الضبط في `disputes` صارت 26,840. لم يتغير نص | 26,840 alternative vocalisations in `disputes`; no text changed |
| [0.12.1][121] | 2026-12-30 | 256,051 | أوجه الضبط صارت 25,853. لم يتغير نص | 25,853 alternative vocalisations; no text changed |
| [0.12.0][120] | 2026-12-30 | 256,051 | تصحيح همزات وحروف في 102 حديث من الكتب التسعة، وأوجه الضبط في `disputes` | letters corrected in 102 hadiths of the Nine Books; alternative vocalisations in `disputes` |
| [0.11.4][114] | 2026-12-29 | 256,051 | الحكم الأخير للألباني في 201 حديث، ونقل أحكام 13 حديثًا في أبي داود إلى أحاديثها | al-Albani's last ruling in 201 hadiths; rulings of 13 Abu Dawud hadiths moved to the right record |
| [0.11.3][113] | 2026-12-28 | 256,051 | الحكم الأخير في 149 حديثًا، وتصحيح سبعة أحكام كانت على غير حديثها | last ruling in 149 hadiths; seven misplaced rulings corrected |
| [0.11.2][112] | 2026-12-28 | 256,051 | تصحيح 14 موضعًا بعد المقابلة بالمطبوع المصوّر، والحكم الأخير في 96 حديثًا | 14 places corrected against scans of the printed books; last ruling in 96 hadiths |
| [0.11.1][111] | 2026-12-28 | 256,051 | تصحيح 137 موضعًا في الأحاديث المأخوذة من طبعات أخرى | 137 places corrected in hadiths taken from other editions |
| [0.11.0][110] | 2026-12-28 | 256,051 | نحو 4,600 حديث كانت ناقصة، وأحكام الألباني من كتبه. **حُذفت سبعة معرّفات مكررة من ابن حبان** | about 4,600 missing hadiths added; rulings from al-Albani's own books. **Seven duplicate Ibn Hibban ids removed** |
| [0.10.0][100] | 2026-12-28 | 251,417 | الشروح في الحزمة الأساسية، والأحكام من 88 ألفًا إلى 139 ألفًا | commentaries in the main bundle; rulings up from 88,000 to 139,000 |
| [0.9.1][091] | 2026-12-26 | 251,417 | توحيد رسم «بن» و«ابن»، وفصل 17 حديثًا كانت داخل غيرها، وتصحيح حدود المتن وأحكام وأسماء رواة | spelling of «بن/ابن» unified; 17 merged hadiths split out; matn boundaries, rulings and narrator names corrected |
| [0.9.0][090] | 2026-12-25 | 251,400 | مراجعة معرّفات الرواة وتراجمهم | narrator ids and biographies checked |
| [0.8.0][080] | 2026-12-25 | 251,400 | توحيد رسم المئات و«الزنا» في بقية الكتب | spelling of the hundreds and «الزنا» unified in the remaining books |
| [0.7.0][070] | 2026-12-25 | 251,400 | ثلاثون حديثًا، وحقل `disputes`، والمعلقات والأقوال في `extras/`، وتصحيح 60 موضعًا | 30 hadiths added; the `disputes` field; `extras/`; 60 corrections |
| [0.6.1][061] | 2026-12-25 | 251,370 | تصحيح تعيين رواة، وستة نصوص في مسند أحمد والدارمي | narrator identifications and six texts in Musnad Ahmad and al-Darimi corrected |
| [0.6.0][060] | 2026-12-25 | 251,370 | معجم رواة مسند أحمد وربط أسانيده | narrator dictionary and chain links of Musnad Ahmad |
| [0.5.0][050] | 2026-12-25 | 251,370 | معجما رواة ابن ماجه والدارمي وربط أسانيدهما | narrator dictionaries and links of Ibn Majah and al-Darimi |
| [0.4.0][040] | 2026-12-24 | 251,370 | معاجم رواة مسلم وأبي داود والترمذي والنسائي والموطأ. ومفتاح جدول `narrators` صار (`collection`, `id`) | narrator dictionaries of Muslim, Abu Dawud, al-Tirmidhi, al-Nasa'i and the Muwatta. The key of `narrators` became (`collection`, `id`) |
| [0.3.1][031] | 2026-12-24 | 251,370 | فصل أحاديث مدموجة في مسند أحمد. **تغيّر 96 معرّفًا**: [الجدول](changes/2026-12-24-split-ahmad.md) | merged hadiths of Musnad Ahmad split. **96 ids changed**: [table](changes/2026-12-24-split-ahmad.md) |
| [0.3.0][030] | 2026-12-24 | 251,348 | تصحيح نص 856 حديثًا: في مسند أحمد والدارمي والموطأ | text corrected in 856 hadiths of Musnad Ahmad, al-Darimi and the Muwatta |
| [0.2.0][020] | 2026-12-24 | 251,348 | الروابط بين الكتب، والأحكام منسوبة إلى أصحابها، ومعجم رواة البخاري | cross-book links, attributed rulings, narrator dictionary of al-Bukhari |
| [0.1.0][010] | 2026-11-21 | 251,348 | أول إصدار | first release |

[13]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.13.0
[122]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.12.2
[121]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.12.1
[120]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.12.0
[114]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.11.4
[113]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.11.3
[112]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.11.2
[111]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.11.1
[110]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.11.0
[100]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.10.0
[091]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.9.1
[090]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.9.0
[080]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.8.0
[070]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.7.0
[061]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.6.1
[060]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.6.0
[050]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.5.0
[040]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.4.0
[031]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.3.1
[030]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.3.0
[020]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.2.0
[010]: https://github.com/samt-qa/open-hadith-data/releases/tag/v0.1.0
