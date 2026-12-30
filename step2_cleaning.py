"""
Step 2: Automated Data Cleaning
-------------------------------
Loads data/dirty_cafe_sales.csv without modifying it, applies transparent and
reproducible cleaning steps, mathematically recovers missing financial values
only when reliable, documents unresolved issues, and saves:
  - data/cleaned_data.csv
  - reports/02_cleaning_log.txt
"""

from pathlib import Path
import numpy as np
import pandas as pd

RAW_DATA_PATH = Path("data") / "dirty_cafe_sales.csv"
CLEANED_DATA_PATH = Path("data") / "cleaned_data.csv"
CLEANING_LOG_PATH = Path("reports") / "02_cleaning_log.txt"

PLACEHOLDER_VALUES = {"ERROR", "UNKNOWN"}
NUMERIC_COLUMNS = ["Quantity", "Price Per Unit", "Total Spent"]
CATEGORICAL_COLUMNS = ["Item", "Payment Method", "Location"]
DATE_COLUMN = "Transaction Date"
ID_COLUMN = "Transaction ID"


def load_raw_data(path: Path) -> pd.DataFrame:
    """Load the raw CSV as strings without auto-converting blanks to NaN."""
    if not path.exists():
        raise FileNotFoundError(f"Raw dataset not found at: {path}")
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def standardize_column_names(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Strip leading/trailing spaces from column names while keeping them readable."""
    df = df.copy()
    original_cols = list(df.columns)
    cleaned_cols = [" ".join(col.strip().split()) for col in original_cols]
    changed = sum(1 for a, b in zip(original_cols, cleaned_cols) if a != b)
    df.columns = cleaned_cols
    return df, changed


def clean_text_whitespace(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Trim leading/trailing spaces from all string cells and count modified cells."""
    df = df.copy()
    trimmed_count = 0
    for col in df.columns:
        stripped = df[col].astype(str).str.strip()
        trimmed_count += int((df[col] != stripped).sum())
        df[col] = stripped
    return df, trimmed_count


def convert_placeholders_and_blanks(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, dict[str, int]]]:
    """
    Convert blank/whitespace strings and ERROR/UNKNOWN placeholders to NaN.
    Returns the updated DataFrame and per-column raw counts before conversion.
    """
    df = df.copy()
    stats: dict[str, dict[str, int]] = {}

    for col in df.columns:
        s = df[col]
        upper = s.str.upper()
        blank_mask = s.eq("")
        error_mask = upper.eq("ERROR")
        unknown_mask = upper.eq("UNKNOWN")

        stats[col] = {
            "genuine_blank": int(blank_mask.sum()),
            "error": int(error_mask.sum()),
            "unknown": int(unknown_mask.sum()),
            "total_missing_before": int((blank_mask | error_mask | unknown_mask).sum()),
        }

        df[col] = s.mask(blank_mask | error_mask | unknown_mask, np.nan)

    return df, stats


def remove_exact_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Remove only confirmed exact duplicate rows (keeping the first occurrence)."""
    dup_count = int(df.duplicated(keep="first").sum())
    df_dedup = df.drop_duplicates(keep="first").reset_index(drop=True)
    return df_dedup, dup_count


def inspect_duplicate_transaction_ids(df: pd.DataFrame) -> dict:
    """
    Check for duplicate Transaction IDs without deleting them, so conflicting
    records are preserved and documented for review.
    """
    valid_ids = df[ID_COLUMN].dropna()
    dup_mask = valid_ids.duplicated(keep=False)
    dup_ids = valid_ids[dup_mask].unique().tolist()
    extra_rows = int(valid_ids.duplicated(keep="first").sum())
    return {
        "unique_duplicate_ids": len(dup_ids),
        "extra_duplicate_rows": extra_rows,
        "sample_ids": dup_ids[:10],
    }


def convert_numeric_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Safely convert Quantity, Price Per Unit, and Total Spent to numeric types."""
    df = df.copy()
    failed_counts: dict[str, int] = {}

    for col in NUMERIC_COLUMNS:
        non_null_before = df[col].notna()
        df[col] = pd.to_numeric(df[col], errors="coerce")
        failed_mask = non_null_before & df[col].isna()
        failed_counts[col] = int(failed_mask.sum())

    return df, failed_counts


def convert_transaction_date(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Safely parse Transaction Date to datetime."""
    df = df.copy()
    non_null_before = df[DATE_COLUMN].notna()
    df[DATE_COLUMN] = pd.to_datetime(df[DATE_COLUMN], errors="coerce")
    failed_count = int((non_null_before & df[DATE_COLUMN].isna()).sum())
    return df, failed_count


def standardize_categorical_values(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Normalize spacing and casing for categorical values without inventing new labels.
    Known values keep clean readable casing (e.g., 'In-store', 'Digital Wallet').
    """
    df = df.copy()
    canonical_map = {
        "in-store": "In-store",
        "takeaway": "Takeaway",
        "cash": "Cash",
        "credit card": "Credit Card",
        "digital wallet": "Digital Wallet",
    }
    changes: dict[str, int] = {}

    for col in CATEGORICAL_COLUMNS:
        before = df[col].copy()
        non_null = df[col].notna()
        cleaned = df.loc[non_null, col].str.replace(r"\s+", " ", regex=True).str.strip()
        lower = cleaned.str.lower()
        df.loc[non_null, col] = lower.map(canonical_map).fillna(cleaned)
        changes[col] = int((before.fillna("<NA>") != df[col].fillna("<NA>")).sum())

    return df, changes


def recover_financial_values(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Mathematically recover Quantity, Price Per Unit, or Total Spent when:
      - Exactly ONE of the three is missing
      - The other two are valid and nonzero where division is required
      - The recovered value is reasonable (positive, integer for Quantity,
        rounded to 2 decimals for currency)
    """
    df = df.copy()
    recovered = {"Quantity": 0, "Price Per Unit": 0, "Total Spent": 0}

    qty = df["Quantity"]
    price = df["Price Per Unit"]
    total = df["Total Spent"]

    # Case 1: Recover Total Spent = Quantity * Price Per Unit
    mask_total = total.isna() & qty.notna() & price.notna() & (qty > 0) & (price > 0)
    df.loc[mask_total, "Total Spent"] = (qty[mask_total] * price[mask_total]).round(2)
    recovered["Total Spent"] = int(mask_total.sum())

    # Refresh references after Case 1 (no overlap with Case 2/3, kept clear)
    qty = df["Quantity"]
    price = df["Price Per Unit"]
    total = df["Total Spent"]

    # Case 2: Recover Quantity = Total Spent / Price Per Unit (must be positive whole number)
    mask_qty = qty.isna() & total.notna() & price.notna() & (total > 0) & (price > 0)
    if mask_qty.any():
        candidate_qty = total[mask_qty] / price[mask_qty]
        rounded_qty = candidate_qty.round(0)
        is_whole = (candidate_qty - rounded_qty).abs() < 1e-6
        valid_qty_idx = candidate_qty[is_whole & (rounded_qty >= 1)].index
        df.loc[valid_qty_idx, "Quantity"] = rounded_qty.loc[valid_qty_idx]
        recovered["Quantity"] = len(valid_qty_idx)

    # Case 3: Recover Price Per Unit = Total Spent / Quantity
    qty = df["Quantity"]
    price = df["Price Per Unit"]
    total = df["Total Spent"]
    mask_price = price.isna() & total.notna() & qty.notna() & (total > 0) & (qty > 0)
    if mask_price.any():
        candidate_price = (total[mask_price] / qty[mask_price]).round(2)
        valid_price_idx = candidate_price[candidate_price > 0].index
        df.loc[valid_price_idx, "Price Per Unit"] = candidate_price.loc[valid_price_idx]
        recovered["Price Per Unit"] = len(valid_price_idx)

    return df, recovered


def audit_remaining_issues(df: pd.DataFrame) -> dict[str, int]:
    """Check for negative numbers, invalid quantities, and arithmetic mismatches."""
    qty = df["Quantity"]
    price = df["Price Per Unit"]
    total = df["Total Spent"]

    neg_qty = int((qty < 0).sum())
    neg_price = int((price < 0).sum())
    neg_total = int((total < 0).sum())
    non_pos_qty = int((qty <= 0).sum())
    non_int_qty = int((qty.dropna() % 1 != 0).sum())

    all_three = qty.notna() & price.notna() & total.notna()
    mismatch_mask = (qty[all_three] * price[all_three] - total[all_three]).abs() > 0.01
    arithmetic_mismatches = int(mismatch_mask.sum())

    return {
        "negative_quantity": neg_qty,
        "negative_price": neg_price,
        "negative_total": neg_total,
        "non_positive_quantity": non_pos_qty,
        "non_integer_quantity": non_int_qty,
        "arithmetic_mismatches": arithmetic_mismatches,
    }


def export_cleaned_data(df: pd.DataFrame, output_path: Path) -> None:
    """Format dates as YYYY-MM-DD and export cleaned dataset preserving NaNs."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_out = df.copy()
    df_out[DATE_COLUMN] = df_out[DATE_COLUMN].dt.strftime("%Y-%m-%d")
    df_out.to_csv(output_path, index=False, na_rep="")


def build_cleaning_log(
    orig_shape: tuple[int, int],
    clean_shape: tuple[int, int],
    col_names_changed: int,
    trimmed_cells: int,
    raw_missing_stats: dict[str, dict[str, int]],
    exact_dups_removed: int,
    dup_id_info: dict,
    num_failed: dict[str, int],
    date_failed: int,
    cat_changes: dict[str, int],
    recovered_counts: dict[str, int],
    remaining_missing: dict[str, int],
    audit_issues: dict[str, int],
) -> str:
    """Build a detailed, beginner-friendly cleaning log."""
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("02. AUTOMATED DATA CLEANING LOG")
    lines.append("=" * 80)
    lines.append(f"Original Dimensions : {orig_shape[0]:,} rows x {orig_shape[1]} columns")
    lines.append(f"Cleaned Dimensions  : {clean_shape[0]:,} rows x {clean_shape[1]} columns")
    lines.append(f"Rows Removed        : {orig_shape[0] - clean_shape[0]:,} (confirmed exact duplicates)")
    lines.append("")

    lines.append("-" * 80)
    lines.append("1. STRUCTURAL & WHITESPACE STANDARDIZATION")
    lines.append("-" * 80)
    lines.append(f"Column names standardized       : {col_names_changed}")
    lines.append(f"Text cells trimmed (whitespace) : {trimmed_cells:,}")
    lines.append(f"Exact duplicate rows removed    : {exact_dups_removed:,}")
    lines.append("Why: Trimming prevents artificial duplicates/categories; removing only")
    lines.append("exact duplicates avoids deleting distinct transactions that share fields.")
    lines.append("")

    lines.append("-" * 80)
    lines.append("2. MISSING VALUES & PLACEHOLDERS (BEFORE VS AFTER)")
    lines.append("-" * 80)
    table_rows = []
    total_before = 0
    total_after = 0
    for col, st in raw_missing_stats.items():
        after_cnt = remaining_missing[col]
        total_before += st["total_missing_before"]
        total_after += after_cnt
        table_rows.append(
            {
                "Column": col,
                "Blank_Before": st["genuine_blank"],
                "ERROR_Before": st["error"],
                "UNKNOWN_Before": st["unknown"],
                "Total_Missing_Before": st["total_missing_before"],
                "Missing_After": after_cnt,
            }
        )
    lines.append(pd.DataFrame(table_rows).to_string(index=False))
    lines.append("")
    lines.append(f"Total Missing Before (Blanks + Placeholders) : {total_before:,}")
    lines.append(f"Total Missing After                          : {total_after:,}")
    lines.append("Why: ERROR and UNKNOWN are non-informative placeholders, so converting them")
    lines.append("to NaN prevents them from corrupting statistics and category counts.")
    lines.append("")

    lines.append("-" * 80)
    lines.append("3. NUMERIC, DATE & CATEGORICAL CONVERSIONS")
    lines.append("-" * 80)
    for col, cnt in num_failed.items():
        lines.append(f"Invalid non-placeholder values coerced to NaN in {col}: {cnt:,}")
    lines.append(f"Invalid non-placeholder values coerced to NaT in {DATE_COLUMN}: {date_failed:,}")
    for col, cnt in cat_changes.items():
        lines.append(f"Standardized text values in {col}: {cnt:,}")
    lines.append("Why: Safe coercion (errors='coerce') preserves valid records while isolating")
    lines.append("unparseable entries instead of crashing or fabricating values.")
    lines.append("")

    lines.append("-" * 80)
    lines.append("4. MATHEMATICAL RECOVERY COUNTS")
    lines.append("-" * 80)
    total_recovered = sum(recovered_counts.values())
    for col, cnt in recovered_counts.items():
        lines.append(f"Recovered {col:15s}: {cnt:,}")
    lines.append(f"Total Values Recovered   : {total_recovered:,}")
    lines.append("Why: When exactly 1 of (Quantity, Price Per Unit, Total Spent) is missing")
    lines.append("and the other 2 are valid positive numbers, the missing value is uniquely")
    lines.append("determined by Total Spent = Quantity * Price Per Unit. Arbitrary means/zeros")
    lines.append("were NOT used because they distort financial totals.")
    lines.append("")

    lines.append("-" * 80)
    lines.append("5. DUPLICATE TRANSACTION IDs & ARITHMETIC / REMAINING ISSUES")
    lines.append("-" * 80)
    lines.append(f"Unique Duplicate Transaction IDs : {dup_id_info['unique_duplicate_ids']:,}")
    lines.append(f"Extra Rows with Duplicate IDs    : {dup_id_info['extra_duplicate_rows']:,}")
    lines.append(f"Negative Quantity Values         : {audit_issues['negative_quantity']:,}")
    lines.append(f"Negative Price Per Unit Values   : {audit_issues['negative_price']:,}")
    lines.append(f"Negative Total Spent Values      : {audit_issues['negative_total']:,}")
    lines.append(f"Non-Positive Quantity Values     : {audit_issues['non_positive_quantity']:,}")
    lines.append(f"Non-Integer Quantity Values      : {audit_issues['non_integer_quantity']:,}")
    lines.append(f"Arithmetic Mismatches (> $0.01)  : {audit_issues['arithmetic_mismatches']:,}")
    lines.append("")
    lines.append("Unresolved Missing Values Policy:")
    lines.append("- Missing Transaction IDs, Items, Payment Methods, Locations, and Dates")
    lines.append("  were intentionally preserved as missing rather than fabricated.")
    lines.append("- Missing financial fields where >= 2 of the 3 values were missing remain")
    lines.append("  NaN so downstream reporting stays honest and accurate.")
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    df_raw = load_raw_data(RAW_DATA_PATH)
    orig_shape = df_raw.shape

    df, col_names_changed = standardize_column_names(df_raw)
    df, trimmed_cells = clean_text_whitespace(df)
    df, raw_missing_stats = convert_placeholders_and_blanks(df)
    df, exact_dups_removed = remove_exact_duplicates(df)
    dup_id_info = inspect_duplicate_transaction_ids(df)
    df, num_failed = convert_numeric_columns(df)
    df, date_failed = convert_transaction_date(df)
    df, cat_changes = standardize_categorical_values(df)
    df, recovered_counts = recover_financial_values(df)

    audit_issues = audit_remaining_issues(df)
    remaining_missing = {col: int(df[col].isna().sum()) for col in df.columns}

    export_cleaned_data(df, CLEANED_DATA_PATH)

    log_text = build_cleaning_log(
        orig_shape=orig_shape,
        clean_shape=df.shape,
        col_names_changed=col_names_changed,
        trimmed_cells=trimmed_cells,
        raw_missing_stats=raw_missing_stats,
        exact_dups_removed=exact_dups_removed,
        dup_id_info=dup_id_info,
        num_failed=num_failed,
        date_failed=date_failed,
        cat_changes=cat_changes,
        recovered_counts=recovered_counts,
        remaining_missing=remaining_missing,
        audit_issues=audit_issues,
    )
    CLEANING_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CLEANING_LOG_PATH.write_text(log_text, encoding="utf-8")

    print("=== Step 2: Data Cleaning Complete ===")
    print(f"Original Shape   : {orig_shape[0]:,} x {orig_shape[1]}")
    print(f"Cleaned Shape    : {df.shape[0]:,} x {df.shape[1]}")
    print(f"Exact Dups Drop  : {exact_dups_removed:,}")
    print(f"Values Recovered : {sum(recovered_counts.values()):,} {recovered_counts}")
    print(f"Cleaned CSV      : {CLEANED_DATA_PATH.as_posix()}")
    print(f"Cleaning Log     : {CLEANING_LOG_PATH.as_posix()}")


if __name__ == "__main__":
    main()
