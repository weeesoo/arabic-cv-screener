# Arabic CV screener

Reads a job posting, reads a folder of Arabic CVs, and returns a ranked shortlist where every score comes with the sentence from the CV that earned it.

## The problem

One job posting for a marketing or sales role in Riyadh or Dubai collects 200-500 CVs in the first week, and Gulf HR teams screen them by hand. At two to three minutes per CV that is 10-25 hours of reading per role, usually done by the same person who is running interviews, so the pile gets skimmed and good candidates are missed. Arabic CVs make it worse: most arrive as Word-generated PDFs with tables, no standard section names, and job titles half in English, so keyword search in an ATS finds little.

## What it does

* Parses the job posting: title, company, city, minimum years, must-have skills from "المتطلبات الأساسية", nice-to-haves from "المتطلبات المفضلة", required languages, duties.
* Reads `.txt`, `.md`, `.docx` and `.pdf` CVs, in Arabic or mixed Arabic/English.
* Extracts name, headline, email, phone, city, years of experience (stated *and* computed from the date ranges), degree and field, languages with levels, skills with evidence, certifications.
* Ranks every candidate against the posting on a fixed 100-point rubric: 40 core skills, 25 experience, 10 nice-to-haves, 10 education, 10 languages, 5 title relevance.
* Writes a Markdown report in Arabic for the hiring manager, a CSV with a UTF-8 BOM for the ATS and Excel, and JSON for anything else.
* Explains itself: each candidate gets "ليه في المركز ده" plus the evidence line for every core skill they matched.
* `--blind` hides names and contact details so the first pass is made on content alone.
* Flags what a recruiter needs to chase: no email, no phone, no clear work history.

## How it works

```
job posting ─► job.parse_job ─► must / nice / min years / languages
                                        │
CVs (.txt .docx .pdf) ─► extract.parse_candidate ─► scoring.screen ─► report
                                        │
                             normalize ─► skills vocabulary
```

* `src/cv_screener/normalize.py` — Arabic normalisation: hamza/taa-marbuta/yaa variants, Arabic-Indic digits, tatweel, punctuation, and the Arabic article, so "إعلانات" and "اعلانات", "تنظيف" and "التنظيف" are one word.
* `src/cv_screener/skills.py` — the skill vocabulary: each skill with every Arabic and English spelling seen on Gulf and Egyptian CVs ("جوجل ادز", "Google Ads", "حملات جوجل").
* `src/cv_screener/extract.py` — section splitter and field extraction, including experience years from merged date ranges ("مارس 2021 - حتى الآن") and from stated totals ("خبرة ٦ سنوات").
* `src/cv_screener/scoring.py` — the rubric, the verdicts and the Arabic reasons.
* `src/cv_screener/report.py` — Markdown, CSV and JSON output.
* `src/cv_screener/loaders.py` — file reading: `.docx` through `zipfile` and the XML part, `.pdf` through `pdftotext` when poppler is installed.

`docs/scoring.md` documents the weights, the verdict rules, and the attributes that are deliberately never read (nationality, gender, marital status, age, photo).

## Quickstart

```bash
cd arabic-cv-screener
python3 -m venv .venv && source .venv/bin/activate
python run.py demo
```

The demo screens six sample Arabic CVs against a real-shaped Saudi job posting and writes `out/screening.md`, `out/shortlist.csv` and `out/screening.json`. Screen your own with `python run.py screen --job job.txt --cvs ./cvs --blind`, and run the tests with `python run.py test`.

Output of the demo, top of the table:

```
#    المرشح                الدرجة   خبرة    أساسي    التقييم
---  --------------------  -------  ------  -------  ------------
١    سارة عبد الرحمن       97.5     ٧.٨     ٥/٥      مطابق قوي
٢    أحمد مصطفى            92.5     ١٠.٩    ٥/٥      مطابق قوي
٣    يوسف إبراهيم          71.1     ٧.٩     ٣/٥      مناسب
```

## Runs without keys

There is no API call anywhere in the default path: the parser is rules, the vocabulary is a Python list, and the samples ship with the repo. `python run.py demo` needs no key, no database and no network. `.docx` needs nothing extra; `.pdf` needs the `pdftotext` binary (poppler), and the tool says exactly that if it is missing instead of failing silently. `.env.example` lists the optional hooks (an LLM re-rank of the top N, an ATS webhook, SMTP delivery), all off by default.

## Business value

Who pays: a Gulf HR team or recruitment agency handling 10-50 roles a month, or a Cairo agency screening for overseas clients.

What it saves: the 10-25 hours of first-pass reading per role, and the cost of the wrong hire that a skimmed pile produces. It also makes screening auditable: the report shows why each CV landed where it did, which is what a client asks for when they disagree with the shortlist.

What to charge: EGP 15,000-30,000 (SAR 3,000-6,000) setup with the client's own skill vocabulary and rubric, then EGP 3,000-6,000 a month per recruiter seat, or a per-role fee of EGP 2,000-4,000. The vocabulary and the weights are configuration, so the second role for the same client is minutes of work.

## بالعربي

المشروع بيقرا إعلان الوظيفة، ويقرا مجلد سير ذاتية عربية، ويطلع قائمة مرشحين مرتبة، وكل درجة معاها السبب والجملة اللي في السيرة.

* **المشكلة:** إعلان وظيفة واحد في الرياض أو دبي بيجيب ٢٠٠-٥٠٠ سيرة في أول أسبوع، والفرز اليدوي بياخد من ١٠ لـ ٢٥ ساعة لكل وظيفة، والسير العربية غالباً PDF من وورد بجداول وعناوين مش موحدة، فالبحث بالكلمات في أنظمة التوظيف بيضيع نص المرشحين.
* **بيعمل إيه:** بيقرا الشروط الأساسية والمفضلة من الإعلان نفسه، ويستخرج الاسم والمسمى والبريد والجوال والمدينة وسنوات الخبرة (المكتوبة والمحسوبة من التواريخ) والمؤهل واللغات والمهارات مع دليل من السيرة، ويرتب الكل على ١٠٠ درجة: ٤٠ للمهارات الأساسية، ٢٥ للخبرة، ١٠ للمفضلة، ١٠ للمؤهل، ١٠ للغات، ٥ لملاءمة المسمى.
* **بيشتغل إزاي:** تطبيع للنص العربي (الهمزات والتاء المربوطة والأرقام العربية وأل التعريف)، وقاموس مهارات فيه كل صيغة عربية وإنجليزية، ومحلل أقسام بيقرا "الخبرة" و"التعليم" و"المهارات"، ومحرك تقييم بقواعد ثابتة، ومخرجات Markdown وCSV وJSON.
* **من غير مفاتيح:** `python run.py demo` بيشتغل على ٦ سير نموذجية ووظيفة تسويق رقمي، ويكتب التقرير في `out/` بدون أي مفتاح أو إنترنت. وضع `--blind` بيخفي الأسماء وبيانات التواصل.
* **القيمة:** بيوفر ساعات الفرز الأولى لكل وظيفة، وبيخلي القرار قابل للمراجعة لأن كل درجة ليها سبب مكتوب. التركيب من ١٥ لـ ٣٠ ألف جنيه، والاشتراك من ٣ لـ ٦ آلاف جنيه شهرياً، أو ٢-٤ آلاف جنيه لكل وظيفة.
* **مش بيستخدم:** الجنسية ولا النوع ولا الحالة الاجتماعية ولا السن ولا الصورة، ودي حاجات مش دليل على الكفاءة ومخالفة للقانون في الخليج ومصر كأساس للاختيار.

## License

MIT. See `LICENSE`.
