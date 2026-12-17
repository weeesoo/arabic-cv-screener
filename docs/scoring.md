# How the ranking works

The score is a rubric, not a black box: every candidate gets the same six
checks, each with a fixed ceiling, and each number in the report can be traced
to a line in the CV.

| Factor | Ceiling | What earns it |
|---|---|---|
| Must-have skills | 40 | share of the skills in "المتطلبات الأساسية" found in the CV |
| Experience | 25 | years worked, capped at the minimum the job asks for |
| Nice-to-have skills | 10 | share of the skills in "المتطلبات المفضلة" found in the CV |
| Education | 10 | bachelor's or above earns the full 10, diploma 6.7, none 0 |
| Languages | 10 | the languages the job asks for, "متقدم" or better counts as full |
| Title relevance | 5 | the job's distinctive words (e.g. "تسويق", "رقمي") in the headline or work history |

## Verdicts

| Verdict | Rule |
|---|---|
| مطابق قوي | score 78+, no missing core skill |
| مناسب | score 58+ |
| حدي | score 42+ |
| غير مناسب | below 42, or half or more of the core skills missing |

The last rule exists because a CV that misses three of five core skills is not
a shortlist candidate however many years it lists, and a score that averages
that away would waste the recruiter's time.

## Experience: stated versus dated

Most CVs state a total ("خبرة 6 سنوات") and also carry date ranges. The parser
reads both:

* `خبرة ٦ سنوات`, `٧ سنوات خبرة` - Arabic-Indic or Latin digits, with or without
  "أكثر من".
* `مارس 2021 - حتى الآن`, `2019 - 2024`, `2016 - 2019` - month names in Arabic,
  open ranges resolved to today, overlapping periods merged before summing, and
  year-only ranges counted as whole years.

The larger of the two wins, and the report records which one it used
(`years_source` in the JSON). Graduation years are not counted: date ranges are
read from the experience section when the CV has one.

## Skills

`src/cv_screener/skills.py` holds the vocabulary. Each skill lists the Arabic
and English spellings seen on Gulf and Egyptian CVs, so "جوجل ادز",
"Google Ads", "إعلانات جوجل" and "حملات جوجل" are one skill. Matching runs on
normalised text: hamza and taa-marbuta variants collapse, Arabic-Indic digits
become ASCII, and the Arabic article is tolerated ("تنظيف" matches
"التنظيف"). Short tokens such as SEO and CRM need a word boundary so "Seoul"
does not match "SEO".

## What is never used

Nationality, gender, marital status, age, religion, photo and address are not
extracted and cannot affect a score. They are not evidence of ability, and
hiring on several of them is illegal in Saudi Arabia, the UAE and Egypt. A
`--blind` run hides names and contact details as well, so a first pass can be
made on content alone.

## Where a human still decides

The score orders the pile; it does not hire. A recruiter reads the top of the
list, the "أدلة" lines give them the sentence to check, and the interview
decides. If the shortlist looks wrong, the weights are in `Weights` and the
skill vocabulary is a list of tuples: both are meant to be edited per client.
