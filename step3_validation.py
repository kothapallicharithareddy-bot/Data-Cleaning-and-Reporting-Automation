"""
Step 3: Automated Data Validation
---------------------------------
Compares the raw dataset (data/dirty_cafe_sales.csv) against the cleaned dataset
(data/cleaned_data.csv), verifies preservation of the original root CSV, and
saves:
  - reports/03_data_validation_report.txt
  - reports/data_quality_comparison.csv
"""

import hashlib
from pathlib import Path
import pandas as pd

ROOT_ORIGINAL_PATH = Path("dirty_cafe_sales.csv")
RAW_DATA_PATH = Path("data") / "dirty_cafe_sales.csv"
CLEANED_DATA_PATH = Path("data") / "cleaned_data.csv"
VALIDATION_REPORT_PATH = Path("reports") / "03_data_validation_report.txt"
COMPARISON_CSV_PATH = Path("reports") / "data_quality_comparison.csv"

PLACEHOLDER_VALUES = {"ERROR", "UNKNOWN"}
NUMERIC_COLUMNS = ["Quantity", "Price Per Unit", "Total Spent"]


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hash of a file to verify byte-for-byte preservation."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def count_raw_missing_and_placeholders(series: pd.Series) -> tuple[int, int]:
    """Return (genuine_blank_count, placeholder_count) for a raw string Series."""
    s = series.astype(str).str.strip()
    genuine_blank = int(s.eq("").sum())
    placeholders = int(s.str.upper().isin(PLACEHOLDER_VALUES).sum())
    return genuine_blank, placeholders


def count_cleaned_placeholders(series: pd.Series) -> int:
    """Count any remaining ERROR or UNKNOWN strings in a cleaned Series."""
    s = series.dropna().astype(str).str.strip().str.upper()
    return int(s.isin(PLACEHOLDER_VALUES).sum())


def main() -> None:
    if not RAW_DATA_PATH.exists():
        raise FileNotFoundError(f"Raw dataset missing: {RAW_DATA_PATH}")
    if not CLEANED_DATA_PATH.exists():
        raise FileNotFoundError(f"Cleaned dataset missing: {CLEANED_DATA_PATH}")

    # Load raw as strings (preserving blanks/placeholders) and cleaned both ways
    df_raw = pd.read_csv(RAW_DATA_PATH, dtype=str, keep_default_na=False)
    df_clean_str = pd.read_csv(CLEANED_DATA_PATH, dtype=str, keep_default_na=False)
    df_clean = pd.read_csv(CLEANED_DATA_PATH, parse_dates=["Transaction Date"])

    raw_rows, raw_cols = df_raw.shape
    clean_rows, clean_cols = df_clean.shape

    # File preservation check
    root_exists = ROOT_ORIGINAL_PATH.exists()
    original_preserved = (
        root_exists and sha256_file(ROOT_ORIGINAL_PATH) == sha256_file(RAW_DATA_PATH)
    )

    # Duplicate checks
    raw_exact_dups = int(df_raw.duplicated(keep="first").sum())
    clean_exact_dups = int(df_clean_str.duplicated(keep="first").sum())

    raw_txn_valid = df_raw["Transaction ID"].str.strip()
    raw_txn_valid = raw_txn_valid[
        ~raw_txn_valid.eq("") & ~raw_txn_valid.str.upper().isin(PLACEHOLDER_VALUES)
    ]
    raw_dup_txn_ids = int(raw_txn_valid[raw_txn_valid.duplicated(keep=False)].nunique())

    clean_txn_valid = df_clean["Transaction ID"].dropna().astype(str).str.strip()
    clean_dup_txn_ids = int(clean_txn_valid[clean_txn_valid.duplicated(keep=False)].nunique())

    # Column-by-column comparison table
    comparison_rows = []
    total_genuine_before = 0
    total_placeholders_before = 0
    total_missing_before = 0
    total_missing_after = 0
    total_placeholders_after = 0

    for col in df_raw.columns:
        clean_col = " ".join(col.strip().split())
        genuine_before, ph_before = count_raw_missing_and_placeholders(df_raw[col])
        missing_before = genuine_before + ph_before
        missing_after = int(df_clean[clean_col].isna().sum())
        ph_after = count_cleaned_placeholders(df_clean[clean_col])

        pct_before = round((missing_before / raw_rows * 100), 2) if raw_rows else 0.0
        pct_after = round((missing_after / clean_rows * 100), 2) if clean_rows else 0.0

        total_genuine_before += genuine_before
        total_placeholders_before += ph_before
        total_missing_before += missing_before
        total_missing_after += missing_after
        total_placeholders_after += ph_after

        comparison_rows.append(
            {
                "Column": clean_col,
                "Genuine_Missing_Before": genuine_before,
                "Placeholders_Before": ph_before,
                "Missing_Before": missing_before,
                "Missing_After": missing_after,
                "Missing_Percent_Before": pct_before,
                "Missing_Percent_After": pct_after,
                "Placeholders_After": ph_after,
            }
        )

    comparison_df = pd.DataFrame(comparison_rows)
    COMPARISON_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    comparison_df.to_csv(COMPARISON_CSV_PATH, index=False)

    # Numeric & Date validation on cleaned dataset
    numeric_checks = {}
    for col in NUMERIC_COLUMNS:
        non_empty_str = df_clean_str[col].str.strip().ne("")
        parsed = pd.to_numeric(df_clean_str.loc[non_empty_str, col], errors="coerce")
        numeric_checks[col] = {
            "dtype": str(df_clean[col].dtype),
            "valid_count": int(df_clean[col].notna().sum()),
            "invalid_non_blank": int(parsed.isna().sum()),
            "negative_count": int((df_clean[col] < 0).sum()),
        }

    date_non_empty = df_clean_str["Transaction Date"].str.strip().ne("")
    date_parsed = pd.to_datetime(
        df_clean_str.loc[date_non_empty, "Transaction Date"], errors="coerce"
    )
    invalid_dates_after = int(date_parsed.isna().sum())
    valid_dates_after = int(df_clean["Transaction Date"].notna().sum())

    # Quantity & arithmetic consistency checks
    non_pos_qty = int((df_clean["Quantity"] <= 0).sum())
    non_int_qty = int((df_clean["Quantity"].dropna() % 1 != 0).sum())
    all_three = (
        df_clean["Quantity"].notna()
        & df_clean["Price Per Unit"].notna()
        & df_clean["Total Spent"].notna()
    )
    arithmetic_mismatches = int(
        ((df_clean.loc[all_three, "Quantity"] * df_clean.loc[all_three, "Price Per Unit"])
         - df_clean.loc[all_three, "Total Spent"]).abs().gt(0.01).sum()
    )

    # Build validation report
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("03. AUTOMATED DATA VALIDATION REPORT")
    lines.append("=" * 80)
    lines.append(f"Raw Dimensions     : {raw_rows:,} rows x {raw_cols} columns")
    lines.append(f"Cleaned Dimensions : {clean_rows:,} rows x {clean_cols} columns")
    lines.append(f"Original File Intact (root == data copy): {original_preserved}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("1. DUPLICATE VALIDATION")
    lines.append("-" * 80)
    lines.append(f"Exact Duplicates Before : {raw_exact_dups:,}")
    lines.append(f"Exact Duplicates After  : {clean_exact_dups:,}")
    lines.append(f"Duplicate Transaction IDs Before : {raw_dup_txn_ids:,}")
    lines.append(f"Duplicate Transaction IDs After  : {clean_dup_txn_ids:,}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("2. MISSING VALUES & PLACEHOLDERS COMPARISON")
    lines.append("-" * 80)
    lines.append(comparison_df.to_string(index=False))
    lines.append("")
    lines.append(f"Genuine Missing Before    : {total_genuine_before:,}")
    lines.append(f"Placeholders Before       : {total_placeholders_before:,}")
    lines.append(f"Total Missing Before      : {total_missing_before:,}")
    lines.append(f"Total Missing After       : {total_missing_after:,}")
    lines.append(f"Remaining Placeholders    : {total_placeholders_after:,}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("3. DATA TYPES, NUMERIC, DATE & ARITHMETIC CHECKS")
    lines.append("-" * 80)
    for col, info in numeric_checks.items():
        lines.append(
            f"{col:15s} | dtype={info['dtype']:8s} | valid={info['valid_count']:,} "
            f"| invalid_non_blank={info['invalid_non_blank']} | negative={info['negative_count']}"
        )
    lines.append(
        f"Transaction Date| dtype={str(df_clean['Transaction Date'].dtype):8s} "
        f"| valid={valid_dates_after:,} | invalid_non_blank={invalid_dates_after}"
    )
    lines.append(f"Non-Positive Quantities  : {non_pos_qty}")
    lines.append(f"Non-Integer Quantities   : {non_int_qty}")
    lines.append(f"Arithmetic Mismatches    : {arithmetic_mismatches}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("4. DATA QUALITY LIMITATIONS & HONEST ASSESSMENT")
    lines.append("-" * 80)
    if total_missing_after > 0:
        lines.append(
            f"Note: {total_missing_after:,} missing values remain in the cleaned dataset "
            "(not 100% complete) because non-recoverable categorical, date, ID, and "
            "multi-missing financial fields were intentionally not fabricated."
        )
    else:
        lines.append("All missing values were resolved.")
    if clean_dup_txn_ids > 0:
        lines.append(
            f"Note: {clean_dup_txn_ids:,} duplicate Transaction IDs remain documented."
        )
    lines.append("")

    VALIDATION_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    VALIDATION_REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")

    print("=== Step 3: Data Validation Complete ===")
    print(f"Original Intact        : {original_preserved}")
    print(f"Total Missing Before   : {total_missing_before:,} (Blanks: {total_genuine_before:,}, Placeholders: {total_placeholders_before:,})")
    print(f"Total Missing After    : {total_missing_after:,}")
    print(f"Placeholders After     : {total_placeholders_after:,}")
    print(f"Arithmetic Mismatches  : {arithmetic_mismatches:,}")
    print(f"Validation Report      : {VALIDATION_REPORT_PATH.as_posix()}")
    print(f"Comparison CSV         : {COMPARISON_CSV_PATH.as_posix()}")


if __name__ == "__main__":
    main()
