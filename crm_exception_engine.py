import re
from pathlib import Path
import pandas as pd


def normalize_phone(raw_phone: str) -> str:
    if pd.isna(raw_phone) or not str(raw_phone).strip():
        return ""
    digits = re.sub(r"\D", "", str(raw_phone))
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 11 and digits.startswith("1"):
        return f"+{digits}"
    if len(digits) >= 8:
        return f"+{digits}"
    return f"INVALID:{digits}"


def normalize_company(raw_company: str) -> str:
    if pd.isna(raw_company) or not str(raw_company).strip():
        return ""
    cleaned = re.sub(
        r"\b(pvt\.?\s*ltd\.?|limited|inc\.?|llc|corp\.?|co\.?)\b",
        "",
        str(raw_company),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[.,]+$", "", re.sub(r"\s+", " ", cleaned)).strip()
    return cleaned.title()


def run_engine(input_csv: str = "sample_leads_raw.csv") -> None:
    encodings = ["utf-8", "latin1", "cp1252"]
    df = None
    for enc in encodings:
        try:
            df = pd.read_csv(input_csv, encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if df is None:
        raise ValueError("Unable to decode input CSV with supported encodings.")

    df["phone_e164"] = df["phone"].apply(normalize_phone)
    df["company_clean"] = df["company"].apply(normalize_company)
    df["email_clean"] = df["email"].fillna("").str.strip().str.lower()

    exceptions = []
    for _, row in df.iterrows():
        flags = []
        if row["phone_e164"].startswith("INVALID:") or row["phone_e164"] == "":
            flags.append("BAD_OR_MISSING_PHONE")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", row["email_clean"]):
            flags.append("INVALID_EMAIL")
        if not str(row.get("owner", "")).strip():
            flags.append("MISSING_OWNER")
        if not str(row.get("status", "")).strip():
            flags.append("MISSING_STATUS")
        exceptions.append(", ".join(flags) if flags else "OK")

    df["exception_flags"] = exceptions

    # Deterministic deduplication key on normalized phone + company
    df["dedup_key"] = df["phone_e164"] + "|" + df["company_clean"].str.lower()
    is_dup = df.duplicated(subset=["dedup_key"], keep="first")
    clean_df = df[~is_dup].drop(columns=["dedup_key"])
    dup_count = int(is_dup.sum())

    Path("output").mkdir(exist_ok=True)
    clean_df.to_csv("output/ghl_hubspot_ready.csv", index=False)

    bad_phone_count = int(df["exception_flags"].str.contains("BAD_OR_MISSING_PHONE").sum())
    missing_owner_count = int(df["exception_flags"].str.contains("MISSING_OWNER").sum())
    invalid_email_count = int(df["exception_flags"].str.contains("INVALID_EMAIL").sum())

    summary_lines = [
        "CRM EXCEPTION & NORMALIZATION AUDIT SUMMARY",
        f"Total input rows: {len(df)}",
        f"Duplicates removed: {dup_count}",
        f"Output rows written: {len(clean_df)}",
        f"Bad/missing phone flags: {bad_phone_count}",
        f"Invalid email flags: {invalid_email_count}",
        f"Missing owner flags: {missing_owner_count}",
    ]
    Path("output/processing_summary.txt").write_text("\n".join(summary_lines), encoding="utf-8")
    print("\n".join(summary_lines))


if __name__ == "__main__":
    run_engine()
