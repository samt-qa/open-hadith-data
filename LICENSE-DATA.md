# Data & documentation license — رخصة البيانات والتوثيق

Copyright (c) 2026 samt-qa

## What is covered / ما تشمله

Licensed under the **Creative Commons Attribution 4.0 International License (CC BY 4.0)**:
https://creativecommons.org/licenses/by/4.0/legalcode

- `decisions/` — documented source fixes and editorial decisions / التصحيحات والقرارات الموثَّقة
- `reports/`, `Docs/`, `PROVENANCE.md`, `README.md` — reports and documentation / التقارير والتوثيق
- `links/`, `vowels/` — cross-book links, narrator dictionary and vocalisation made by this project / الروابط بين الكتب، ومعجم الرواة، وتشكيل المشروع
- `text_vowelled` in the release — the same vocalisation, made by this project for the Nine Books; the hadith text itself stays in the public domain / `text_vowelled` في الإصدار: تشكيل المشروع نفسه للكتب التسعة، وأما نص الحديث فملك عام
- the record structure, collation results and corrections this project produces / بنية السجلات ونتائج المقابلة والتصحيحات التي ينتجها المشروع

The code (`scripts/`, `tests/`, `Makefile`) is under the MIT license in `LICENSE`.

## What is NOT covered / ما لا تشمله

- **Hadith texts (matn and isnad)** are classical works in the public domain. No one owns them, including this project.
  **متون الأحاديث وأسانيدها** نصوص تراثية ملك عام، لا يملكها أحد، ولا هذا المشروع.
- **Scholars' rulings** (`gradings/`) are quoted and attributed to each scholar. They remain theirs. The project owner reports that the publishers did not object to their inclusion (see `Docs/changes/2026-12-22-gradings.md`). If you hold rights and object, open an issue and they will be removed.
  **أحكام العلماء** (`gradings/`) منقولة منسوبة إلى أصحابها، وتبقى لهم. أفاد مالك المشروع بأن المكتبات لم تمانع. ومن له حق ويعترض فليفتح بلاغًا، وتُزال.
- **Rulings from other sources** in the same files (field `source`), and their extracts in `decisions/gradings-classical/` and `decisions/gradings-albani/`: those marked `external-db` come from the external database described below, on the same terms. The rest are quoted from classical works (al-Haythami, al-Dhahabi, and the authors' own words) and from al-Albani's own books, which remain under their owners' rights.
  **الأحكام المأخوذة من غير الطبعات** في الملفات نفسها (وفيها `source`)، ومستخرجاتها في `decisions/gradings-classical/` و`decisions/gradings-albani/`: ما كان `external-db` فمن القاعدة الخارجية المذكورة أدناه وبحكمها. وما عداه منقول من كتب المتقدمين، ومن كتب الألباني نفسه، وهي على حقوق أصحابها.
- **Commentaries** (`sharh/`, and the `sharh` tables of the SQLite file) are included in the main package but are not covered by this license. Most come from the external database described below. The rest are works of classical authors taken from digital copies, without the editors' vocalisation and without the footnotes we could identify. The rights of each edition were not reviewed. If you hold rights and object, open an issue and they will be removed.
  **الشروح** (`sharh/` وجداول `sharh` في SQLite) داخل الحزمة الأساسية، ولا تشملها هذه الرخصة. أكثرها من القاعدة الخارجية المذكورة أدناه. والباقي لمؤلفين متقدمين من نسخ رقمية، بلا تشكيل الطبعة ولا ما أمكن تمييزه من حواشيها. ولم تُراجع حقوق كل طبعة. ومن له حق ويعترض فليفتح بلاغًا، وتُزال.
- **Hadiths taken from other editions** (records with `added.edition`, and `decisions/added-editions/`): the hadith texts are classical, but this license grants nothing over the editors' work in those editions. One of them, the Dar al-Ta'sil edition of Abdurrazzaq's Musannaf (655 reports, ids `abdurrazzaq:t…`), prints a notice forbidding quotation without written permission; see `PROVENANCE.md`. If you hold rights and object, open an issue and they will be removed.
  **الأحاديث المأخوذة من طبعات أخرى** (ما فيه `added.edition`، و`decisions/added-editions/`): متونها تراث، ولا تمنح هذه الرخصة شيئًا في عمل محققي تلك الطبعات. وفي إحداها، وهي مصنف عبد الرزاق ط دار التأصيل (655 أثرًا، معرّفاتها `abdurrazzaq:t…`)، عبارة تمنع الاقتباس بلا إذن خطي، ونصها في `PROVENANCE.md`. ومن له حق ويعترض فليفتح بلاغًا، وتُزال.
- **Ibn Hajar's Taqrib al-Tahdhib** (`taqrib_text` in `vowels/names/`) is a classical work in the public domain.
  **تقريب التهذيب** لابن حجر (`taqrib_text`) تراث ملك عام.
- **Modern editors' work** — footnotes (`notes`), the raw `grades` field, and an edition's own vocalisation and numbering — belongs to those editors and publishers. This license grants no rights over it.
  **عمل المحققين المعاصرين**: حواشيهم وتشكيل طبعاتهم وترقيمها، حقٌّ لأصحابه، ولا تمنح هذه الرخصة فيه شيئًا.
- **The external database** was supplied by the project owner. Commentaries and rulings taken from it are in the main package, marked `external-db`. The rest of it (takhrij, subjects, biographical sayings, narrator cards) left this repository on 2027-01-02. It was published in releases 0.7.0 to 0.13.0 as `external.zip`. The owner states that no rights attach to it; this has not been independently verified. This license does not cover anything taken from it. If you hold rights and object, open an issue and they will be removed.
  **القاعدة الخارجية** قدّمها المالك. وما أُخذ منها من الشروح والأحكام في الحزمة الأساسية، وعلامته `external-db`. وبقيتها (التخريج والموضوعات وأقوال العلماء في الرواة وبطاقات الرواة) أُخرجت من هذا المستودع في 2027-01-02، وكانت تُنشر في الإصدارات من 0.7.0 إلى 0.13.0 باسم `external.zip`. أفاد المالك بأنه لا حقوق فيها، ولم يُتحقق من ذلك استقلالًا. ولا تشمل هذه الرخصة شيئًا مما أُخذ منها. ومن له حق ويعترض فليفتح بلاغًا، وتُزال.
- **Source files** from al-Maktaba al-Shamela / turath are not redistributed here; see `PROVENANCE.md`.
  **ملفات الشاملة/تراث** الأصلية لا تُوزَّع هنا.

## Attribution / صيغة النسبة

> open-hadith-data by samt-qa — https://github.com/samt-qa/open-hadith-data — CC BY 4.0
