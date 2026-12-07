# CRM-Exception-Engine-1


# Zero-Friction Lead Normalization & CRM Exception Engine

Offline Python pipeline (`Pandas` + `Regex`) that normalizes raw B2B lead CSVs for CRM imports (GoHighLevel / HubSpot), flags field/ownership exceptions, deduplicates records, and writes an audit summary (`output/processing_summary.txt`).

## Quick Run
```bash
python crm_exception_engine.py
