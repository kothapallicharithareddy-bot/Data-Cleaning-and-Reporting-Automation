"""
Step 1: Automated Data Inspection
---------------------------------
Reads the raw cafe sales dataset (data/dirty_cafe_sales.csv) without modifying it,
inspects structural, completeness, consistency, numeric, and date issues, and saves
a detailed report to reports/01_data_inspection_report.txt.
"""

from pathlib import Path
import pandas as pd

# Relative paths so the project works on any machine
RAW_DATA_PATH = Path("data") / "dirty_cafe_sales.csv"
REPORT_PATH = Path("reports") / "01_data_inspection_report.txt"

PLACEHOLDER_VALUES = {"ERROR", "UNKNOWN"}


def is_blank_or_whitespace(series: pd.Series) -> pd.Series:
    """Return True where values are empty strings or contain only whitespace."""
    return series.astype(str).str.strip().eq("")


def is_placeholder(series: pd.Series) -> pd.Series:
    """Return True where stripped uppercase values match known placeholders."""
    return series.astype(str).str.strip().str.upper().isin(PLACEHOLDER_VALUES)


def format_table(df_table: pd.DataFrame) -> str:
    """Convert a DataFrame into a clean, readable plain-text table."""
    return df_table.to_string(index=False)


def inspect_dataset(raw_path: Path) -> tuple[str, dict]:
    """Run all inspection checks on the raw CSV and return report text + summary dict."""
    if not raw_path.exists():
        raise FileNotFoundError(f"Raw dataset not found at: {raw_path}")

    # Read all columns as strings without converting blanks to NaN so we can
    # accurately distinguish genuine blanks, whitespace-only cells, and placeholders.
    df_raw = pd.read_csv(raw_path, dtype=str, keep_default_na=False)
    # Also read with default pandas inference to inspect default inferred dtypes
    df_inferred = pd.read_csv(raw_path)

    total_rows, total_cols = df_raw.shape
    lines: list[str] = []

    lines.append("=" * 80)
    lines.append("01. AUTOMATED DATA INSPECTION REPORT")
    lines.append("=" * 80)
    lines.append(f"Source File : {raw_path.as_posix()}")
    lines.append(f"Dimensions  : {total_rows:,} rows x {total_cols} columns")
    lines.append("")

    # 1. Column names & inferred data types
    lines.append("-" * 80)
    lines.append("1. COLUMN NAMES AND INFERRED DATA TYPES")
    lines.append("-" * 80)
    col_info = []
    for col in df_raw.columns:
        has_col_ws = col != col.strip()
        col_info.append(
            {
                "Column": col,
                "Inferred_Dtype": str(df_inferred[col].dtype),
                "Column_Name_Has_Whitespace": has_col_ws,
            }
        )
    lines.append(format_table(pd.DataFrame(col_info)))
    lines.append("")

    # 2. Missing values, placeholders, and whitespace per column
    lines.append("-" * 80)
    lines.append("2. MISSING VALUES, PLACEHOLDERS, AND WHITESPACE BY COLUMN")
    lines.append("-" * 80)
    lines.append(
        "Note: 'Potential_Missing' = Genuine_Blank_Or_Whitespace + ERROR + UNKNOWN."
    )
    missing_rows = []
    total_potential_missing = 0
    total_genuine_missing = 0
    total_error = 0
    total_unknown = 0
    total_ws_cells = 0

    for col in df_raw.columns:
        s = df_raw[col]
        blank_mask = is_blank_or_whitespace(s)
        upper_stripped = s.str.strip().str.upper()
        error_mask = upper_stripped.eq("ERROR")
        unknown_mask = upper_stripped.eq("UNKNOWN")
        potential_mask = blank_mask | error_mask | unknown_mask
        ws_mask = s.ne(s.str.strip())

        genuine_cnt = int(blank_mask.sum())
        error_cnt = int(error_mask.sum())
        unknown_cnt = int(unknown_mask.sum())
        potential_cnt = int(potential_mask.sum())
        ws_cnt = int(ws_mask.sum())
        pct = (potential_cnt / total_rows * 100) if total_rows > 0 else 0.0

        total_genuine_missing += genuine_cnt
        total_error += error_cnt
        total_unknown += unknown_cnt
        total_potential_missing += potential_cnt
        total_ws_cells += ws_cnt

        missing_rows.append(
            {
                "Column": col,
                "Genuine_Blank": genuine_cnt,
                "ERROR": error_cnt,
                "UNKNOWN": unknown_cnt,
                "Potential_Missing": potential_cnt,
                "Missing_%": f"{pct:.2f}%",
                "Leading_Trailing_WS": ws_cnt,
            }
        )

    lines.append(format_table(pd.DataFrame(missing_rows)))
    lines.append("")
    lines.append(f"Total Genuine Blank/Whitespace Cells : {total_genuine_missing:,}")
    lines.append(f"Total ERROR Placeholders             : {total_error:,}")
    lines.append(f"Total UNKNOWN Placeholders           : {total_unknown:,}")
    lines.append(f"Total Potential Missing Values       : {total_potential_missing:,}")
    lines.append(f"Cells with Leading/Trailing Spaces   : {total_ws_cells:,}")
    lines.append("")

    # 3. Duplicate checks
    lines.append("-" * 80)
    lines.append("3. DUPLICATE ROW AND TRANSACTION ID CHECKS")
    lines.append("-" * 80)
    exact_dup_rows = int(df_raw.duplicated(keep="first").sum())
    df_stripped = df_raw.apply(lambda c: c.str.strip())
    stripped_dup_rows = int(df_stripped.duplicated(keep="first").sum())

    txn_col = "Transaction ID"
    valid_txn_mask = ~(is_blank_or_whitespace(df_raw[txn_col]) | is_placeholder(df_raw[txn_col]))
    valid_txns = df_raw.loc[valid_txn_mask, txn_col].str.strip()
    dup_txn_extra_rows = int(valid_txns.duplicated(keep="first").sum())
    dup_txn_ids = valid_txns[valid_txns.duplicated(keep=False)].unique()

    lines.append(f"Exact Duplicate Rows (raw)                : {exact_dup_rows:,}")
    lines.append(f"Exact Duplicate Rows (after trim)         : {stripped_dup_rows:,}")
    lines.append(f"Duplicate Transaction IDs (unique IDs)    : {len(dup_txn_ids):,}")
    lines.append(f"Extra Rows with Duplicate Transaction IDs : {dup_txn_extra_rows:,}")
    if len(dup_txn_ids) > 0:
        sample_ids = ", ".join(dup_txn_ids[:10])
        lines.append(f"Sample Duplicate IDs                      : {sample_ids}")
    lines.append("")

    # 4. Invalid numeric values & descriptive statistics
    lines.append("-" * 80)
    lines.append("4. NUMERIC COLUMN VALIDATION & DESCRIPTIVE STATISTICS")
    lines.append("-" * 80)
    numeric_cols = ["Quantity", "Price Per Unit", "Total Spent"]
    num_validation_rows = []
    numeric_clean_df = pd.DataFrame()

    for col in numeric_cols:
        s = df_raw[col].str.strip()
        missing_or_ph = is_blank_or_whitespace(s) | is_placeholder(s)
        non_empty_non_ph = s[~missing_or_ph]
        parsed = pd.to_numeric(non_empty_non_ph, errors="coerce")
        invalid_mask = parsed.isna()
        invalid_count = int(invalid_mask.sum())
        negative_count = int((parsed < 0).sum())
        zero_count = int((parsed == 0).sum())

        numeric_clean_df[col] = pd.to_numeric(s.where(~missing_or_ph), errors="coerce")
        num_validation_rows.append(
            {
                "Column": col,
                "Valid_Numeric": int(parsed.notna().sum()),
                "Invalid_NonPlaceholder": invalid_count,
                "Negative_Values": negative_count,
                "Zero_Values": zero_count,
            }
        )

    lines.append(format_table(pd.DataFrame(num_validation_rows)))
    lines.append("")
    lines.append("Descriptive Statistics (Valid Numeric Values Only):")
    desc = numeric_clean_df.describe().T.reset_index().rename(columns={"index": "Column"})
    for stat_col in ["mean", "std", "min", "25%", "50%", "75%", "max"]:
        if stat_col in desc.columns:
            desc[stat_col] = desc[stat_col].round(3)
    lines.append(format_table(desc))
    lines.append("")

    # 5. Date validation
    lines.append("-" * 80)
    lines.append("5. TRANSACTION DATE VALIDATION")
    lines.append("-" * 80)
    date_s = df_raw["Transaction Date"].str.strip()
    date_missing_or_ph = is_blank_or_whitespace(date_s) | is_placeholder(date_s)
    date_non_ph = date_s[~date_missing_or_ph]
    parsed_dates = pd.to_datetime(date_non_ph, errors="coerce")
    invalid_dates = date_non_ph[parsed_dates.isna()]

    lines.append(f"Valid Parsed Dates       : {int(parsed_dates.notna().sum()):,}")
    lines.append(f"Blank/Placeholder Dates  : {int(date_missing_or_ph.sum()):,}")
    lines.append(f"Invalid Non-Placeholder  : {int(parsed_dates.isna().sum()):,}")
    if parsed_dates.notna().any():
        lines.append(f"Earliest Valid Date      : {parsed_dates.min().strftime('%Y-%m-%d')}")
        lines.append(f"Latest Valid Date        : {parsed_dates.max().strftime('%Y-%m-%d')}")
    if len(invalid_dates) > 0:
        lines.append(f"Sample Invalid Dates     : {', '.join(invalid_dates.unique()[:10])}")
    lines.append("")

    # 6. Categorical frequency counts & consistency check
    lines.append("-" * 80)
    lines.append("6. CATEGORICAL COLUMNS: FREQUENCY COUNTS & CONSISTENCY")
    lines.append("-" * 80)
    cat_cols = ["Item", "Payment Method", "Location"]
    for col in cat_cols:
        s = df_raw[col].str.strip()
        s_labeled = s.replace("", "<BLANK>")
        vc = s_labeled.value_counts(dropna=False).reset_index()
        vc.columns = [col, "Count"]
        vc["Percent"] = (vc["Count"] / total_rows * 100).round(2).astype(str) + "%"

        # Check case-insensitive collisions (e.g. "Coffee" vs "coffee")
        non_ph = s[~(is_blank_or_whitespace(s) | is_placeholder(s))]
        case_variants = non_ph.groupby(non_ph.str.lower()).nunique()
        inconsistent_cases = int((case_variants > 1).sum())

        lines.append(f"Column: {col} (Case-variant groups: {inconsistent_cases})")
        lines.append(format_table(vc))
        lines.append("")

    report_text = "\n".join(lines)
    summary = {
        "rows": total_rows,
        "cols": total_cols,
        "genuine_missing": total_genuine_missing,
        "error_placeholders": total_error,
        "unknown_placeholders": total_unknown,
        "potential_missing": total_potential_missing,
        "exact_duplicates": exact_dup_rows,
        "duplicate_txn_ids": len(dup_txn_ids),
    }
    return report_text, summary


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report_text, summary = inspect_dataset(RAW_DATA_PATH)
    REPORT_PATH.write_text(report_text, encoding="utf-8")

    print("=== Step 1: Data Inspection Complete ===")
    print(f"Dataset          : {RAW_DATA_PATH.as_posix()}")
    print(f"Dimensions       : {summary['rows']:,} rows x {summary['cols']} columns")
    print(f"Genuine Blanks   : {summary['genuine_missing']:,}")
    print(f"ERROR Values     : {summary['error_placeholders']:,}")
    print(f"UNKNOWN Values   : {summary['unknown_placeholders']:,}")
    print(f"Potential Missing: {summary['potential_missing']:,}")
    print(f"Exact Duplicates : {summary['exact_duplicates']:,}")
    print(f"Duplicate Txn IDs: {summary['duplicate_txn_ids']:,}")
    print(f"Report saved to  : {REPORT_PATH.as_posix()}")


if __name__ == "__main__":
    main()
