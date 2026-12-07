"""CRM Exception Engine — offline lead normalization + dedupe pipeline.

Reads a raw B2B lead CSV, normalizes fields, validates email/phone format,
de-duplicates on first occurrence (email + phone), and writes CRM-ready
outputs plus an audit trail. No network calls.
"""
from pathlib import Path
import re
import pandas as pd

DEFAULT_INPUT = "data/sample_leads_raw.csv"
OUTPUT_DIR = Path("output")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_phone(raw) -> str:
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return f"INVALID:{digits}" if digits else ""
    return f"+1{digits}"


def normalize_company(raw) -> str:
    cleaned = re.sub(r"\s+", " ", str(raw or "")).strip()
    return cleaned.title() if cleaned else ""


def normalize_email(raw) -> str:
    return str(raw or "").strip().lower()


def run_engine(input_csv: str = DEFAULT_INPUT) -> None:
    df = None
    for enc in ("utf-8", "latin1", "cp1252"):
        try:
            df = pd.read_csv(input_csv, encoding=enc, dtype=str, keep_default_na=False)
            break
        except UnicodeDecodeError:
            continue
    if df is None:
        raise ValueError("Unable to decode input CSV with supported encodings.")

    # Case/whitespace-tolerant headers -> snake_case
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    for col in ("first_name", "last_name", "phone", "email", "company", "domain"):
        if col not in df.columns:
            df[col] = ""

    df["phone_e164"] = df["phone"].apply(normalize_phone)
    df["company_clean"] = df["company"].apply(normalize_company)
    df["email_clean"] = df["email"].apply(normalize_email)
    df["domain_clean"] = df.apply(
        lambda r: r["domain"].strip().lower() if str(r["domain"]).strip()
        else (r["email_clean"].split("@", 1)[1] if "@" in r["email_clean"] else ""),
        axis=1,
    )

    # ---- flag pass (first occurrence wins) ----
    email_seen, phone_seen, flags_col = {}, {}, []
    for idx, row in df.iterrows():
        flags = []
        if row["email_clean"] and not EMAIL_RE.match(row["email_clean"]):
            flags.append("INVALID_EMAIL")
        if not row["phone_e164"] or row["phone_e164"].startswith("INVALID:"):
            flags.append("BAD_OR_MISSING_PHONE")
        if row["email_clean"] in email_seen and row["email_clean"]:
            flags.append("DUPLICATE_EMAIL")
        if row["phone_e164"] in phone_seen and row["phone_e164"]:
            flags.append("DUPLICATE_PHONE")
        if row["email_clean"]:
            email_seen.setdefault(row["email_clean"], idx)
        if row["phone_e164"]:
            phone_seen.setdefault(row["phone_e164"], idx)
        flags_col.append(";".join(flags) if flags else "OK")
    df["exception_flags"] = flags_col

    dup_mask = df["exception_flags"].str.contains("DUPLICATE_EMAIL|DUPLICATE_PHONE")
    clean_df, dup_df = df[~dup_mask].copy(), df[dup_mask].copy()
    if not dup_df.empty:
        dup_df["duplicate_of_row"] = dup_df.apply(
            lambda r: email_seen.get(r["email_clean"], 0)
            if "DUPLICATE_EMAIL" in r["exception_flags"]
            else phone_seen.get(r["phone_e164"], 0),
            axis=1,
        )

    OUTPUT_DIR.mkdir(exist_ok=True)
    out_cols = ["first_name", "last_name", "phone_e164", "email_clean", "company_clean", "domain_clean"]
    rename = {"first_name": "First Name", "last_name": "Last Name", "phone_e164": "Phone",
              "email_clean": "Email", "company_clean": "Company", "domain_clean": "Domain"}

    clean_out = clean_df[out_cols].rename(columns=rename)
    clean_out.to_csv(OUTPUT_DIR / "clean_leads.csv", index=False, encoding="utf-8")
    try:
        clean_out.to_excel(OUTPUT_DIR / "clean_leads.xlsx", index=False)
    except Exception as exc:
        print(f"[warn] XLSX export skipped: {exc}")

    if dup_df.empty:
        pd.DataFrame(columns=list(rename.values()) + ["duplicate_of_row", "exception_flags"]).to_csv(
            OUTPUT_DIR / "duplicates_removed.csv", index=False, encoding="utf-8")
    else:
        dup_df[out_cols + ["duplicate_of_row", "exception_flags"]].rename(columns=rename).to_csv(
            OUTPUT_DIR / "duplicates_removed.csv", index=False, encoding="utf-8")

    df[out_cols + ["exception_flags"]].rename(columns=rename).to_csv(
        OUTPUT_DIR / "audit_report.csv", index=False, encoding="utf-8")

    summary = [
        "Processing Summary",
        "==================",
        f"Input file: {input_csv}",
        f"Total records read: {len(df)}",
        f"Clean records exported: {len(clean_df)}",
        f"Duplicate records removed: {len(dup_df)}",
        f"Records with at least one flag: {int((df['exception_flags'] != 'OK').sum())}",
        "",
        "Flag counts:",
        f"  DUPLICATE_EMAIL: {int(df['exception_flags'].str.contains('DUPLICATE_EMAIL').sum())}",
        f"  DUPLICATE_PHONE: {int(df['exception_flags'].str.contains('DUPLICATE_PHONE').sum())}",
        "",
        "Limits:",
        "  - Phone format validated only (no reachability check).",
        "  - Email syntax validated only (no deliverability check).",
        "  - Duplicates removed by first-occurrence rule.",
        "",
        "Outputs:",
        "  - clean_leads.csv",
        "  - clean_leads.xlsx",
        "  - audit_report.csv",
        "  - duplicates_removed.csv",
    ]
    (OUTPUT_DIR / "processing_summary.txt").write_text("\n".join(summary), encoding="utf-8")
    print("\n".join(summary))


if __name__ == "__main__":
    run_engine()