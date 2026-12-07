# CRM Exception Engine

**Zero-Friction Lead Normalization & CRM Exception Engine** — an offline Python pipeline
(Pandas + Regex) that turns messy B2B lead exports into CRM-ready files for
GoHighLevel / HubSpot imports. It normalizes fields, validates email/phone format,
de-duplicates records with a first-occurrence rule, logs every exception, and writes
a processing summary.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Pandas](https://img.shields.io/badge/pandas-2.x-150458)
![License](https://img.shields.io/badge/license-MIT-green)
![Status](https://img.shields.io/badge/status-active-brightgreen)

---

## Why this exists

Raw lead lists are never import-ready. They arrive with inconsistent phone formats,
mixed-case emails, duplicated rows, blank fields, and company names that don't match
their email domains. Importing them as-is pollutes the CRM, creates duplicate contacts,
and breaks automation workflows.

This engine runs a deterministic, fully offline normalization + exception pass, so you
can review exactly what changed before anything hits your CRM.

---

## Features

- **Field normalization** — trims whitespace, lowercases emails, converts phones to a
  consistent `+1XXXXXXXXXX` format, derives `Domain` from the email when missing.
- **Format validation** — regex-based email syntax and phone-length checks
  (format only, no network calls).
- **De-duplication** — first-occurrence rule on normalized email + phone; duplicates are
  moved to a separate file instead of being silently dropped.
- **Exception logging** — every flagged record is written to `duplicates_removed.csv`
  with the original values, the row it duplicates, and audit flags.
- **Multi-format export** — CSV (UTF-8) + XLSX + machine-readable processing summary.
- **100% offline & deterministic** — no APIs, no enrichment calls, no hidden state.
  Same input always produces the same output.

---

## Repository structure

~~~
CRM-Exception-Engine-1/
├── crm_exception_engine.py     # the pipeline
├── data/
│   └── sample_leads_raw.csv    # sanitized demo input
├── output/                     # generated files (git-ignored)
├── docs/
│   └── processing_summary_example.txt
├── requirements.txt
└── README.md
~~~

---

## Requirements

- Python 3.9+
- `pandas`
- `openpyxl` (required for `.xlsx` export)

~~~bash
pip install -r requirements.txt
~~~

---

## Quick start

~~~bash
git clone https://github.com/shreyas18657/CRM-Exception-Engine-1.git
cd CRM-Exception-Engine-1

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
python crm_exception_engine.py
~~~

Outputs are written to `output/`. By default the script reads
`data/sample_leads_raw.csv`; point it at your own export by editing the input path
config near the top of `crm_exception_engine.py`.

---

## Input format

A CSV with the following columns (order does not matter; names are case-insensitive):

| Column | Required | Notes |
|---|---|---|
| `First Name` | ✅ | free text |
| `Last Name` | ➖ | may be blank |
| `Phone` | ✅ | any format — `(469) 555-0000`, `4695550000`, `+1 972 555 0002` |
| `Email` | ✅ | used as the primary dedupe key |
| `Company` | ➖ | normalized/whitespace-collapsed |
| `Domain` | ➖ | auto-derived from email if missing |

---

## Pipeline stages

1. **Ingest** — read raw CSV, coerce all fields to string, strip control characters.
2. **Normalize** — trim, lowercase emails, canonicalize phones, derive domain.
3. **Validate** — regex email syntax + phone digit-count checks.
4. **Deduplicate** — match on normalized email/phone, keep first occurrence.
5. **Flag** — attach exception flags to every affected record.
6. **Export** — write clean file, duplicate log, audit report, and summary.

---

## Output files

| File | Contents |
|---|---|
| `output/clean_leads.csv` | CRM-ready records (normalized, de-duplicated) |
| `output/clean_leads.xlsx` | same data as a formatted workbook |
| `output/duplicates_removed.csv` | every dropped row + original values + duplicate-of row + reason |
| `output/audit_report.csv` | full record-level audit trail with flags |
| `output/processing_summary.txt` | run-level counts, flag totals, and scope limits |

---

## Normalization rules

| Field | Rule | Example |
|---|---|---|
| Email | trim, lowercase, syntax-validate | `AJ@TurquoiseHorizon.com` → `aj@turquoisehorizon.com` |
| Phone | strip non-digits, prefix country code, `+1XXXXXXXXXX` | `(469) 555-0000` → `+14695550000` |
| Domain | extracted from email domain | `aj@turquoisehorizon.com` → `turquoisehorizon.com` |
| Company | whitespace collapse, trimmed | `Dallas  Events  LLC` → `Dallas Events LLC` |
| Names | trimmed, blank-safe | `""` → `""` (not `NaN`) |

---

## Exception flags

| Flag | Meaning |
|---|---|
| `DUPLICATE_EMAIL` | email already seen on an earlier row |
| `DUPLICATE_PHONE` | phone already seen on an earlier row |

Flags are written to `duplicates_removed.csv` (and mirrored in `audit_report.csv`).

---

## Example processing summary

~~~
Processing Summary
==================
Input file: messy_leads.csv
Total records read: 778
Clean records exported: 763
Duplicate records removed: 15
Records with at least one flag: 15

Flag counts:
  DUPLICATE_EMAIL: 15
  DUPLICATE_PHONE: 15

Limits:
  - Phone format validated only (no reachability check).
  - Email syntax validated only (no deliverability check).
  - Duplicates removed by first-occurrence rule.

Outputs:
  - clean_leads.csv
  - clean_leads.xlsx
  - audit_report.csv
  - duplicates_removed.csv
~~~

> The numbers above are from a full private run. The bundled sample is smaller and
> exists only to demonstrate the flags and output format.

---

## Known limitations

- **Name splitting is heuristic.** Single-token names, salutations (`A`, `Dr.`), and
  multi-part surnames can land in the wrong column; review `First Name`/`Last Name`
  before import.
- **Encoding.** Non-UTF-8 source files can produce mojibake (`Galv?­n`); re-export the
  source as UTF-8 first. Diacritics are preserved on a UTF-8 round-trip.
- **Duplicate reasons are coarse.** Rows are flagged with combined `DUPLICATE_EMAIL` /
  `DUPLICATE_PHONE` reasons rather than the single field that actually matched.
- **No reachability or deliverability checks** — by design, to keep the pipeline
  offline and deterministic.
- **Company and Domain are inferred** from existing values / email domain; they are not
  verified against any registry.
- **Configuration is code-based** — input path, output directory, and dedupe strategy
  live as constants in `crm_exception_engine.py`; there are no CLI flags yet.

---

## Privacy & data handling

This repository ships **only synthetic sample data**. No real contact records are
included. `output/` is git-ignored so generated files — which contain PII — never get
committed. If you fork this and run it on real lists, keep your inputs and outputs out
of version control.

---

## Roadmap

- [ ] Per-field duplicate reasons (email-only vs phone-only vs both)
- [ ] Salutation/suffix-aware name parsing (`Dr.`, `Jr.`, `PhD`)
- [ ] Unicode normalization pass (`unicodedata` / `ftfy`)
- [ ] CLI arguments (`--input`, `--output`, `--keep`)
- [ ] Pytest suite with golden-file fixtures
- [ ] Optional HubSpot / GoHighLevel API push adapter

---

## Contributing

Issues and PRs are welcome. Please run the script against
`data/sample_leads_raw.csv` before submitting and keep the diff focused.

---

## License

MIT

---

## Author

**Shreyas** — [@shreyas18657](https://github.com/shreyas18657)
