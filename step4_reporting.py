"""
Step 4: Automated Reporting and Visualizations
--------------------------------------------
Generates 4 visualizations in visualizations/ and a comprehensive final report
at reports/04_automated_final_report.txt using only the cleaned dataset and
existing validation/cleaning outputs (no hardcoded statistics).
"""

import re
from pathlib import Path
import matplotlib

matplotlib.use("Agg")  # Non-interactive backend so charts save without blocking
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

CLEANED_DATA_PATH = Path("data") / "cleaned_data.csv"
COMPARISON_CSV_PATH = Path("reports") / "data_quality_comparison.csv"
CLEANING_LOG_PATH = Path("reports") / "02_cleaning_log.txt"
VALIDATION_REPORT_PATH = Path("reports") / "03_data_validation_report.txt"
FINAL_REPORT_PATH = Path("reports") / "04_automated_final_report.txt"
VIS_DIR = Path("visualizations")

CHART_1_PATH = VIS_DIR / "01_data_quality_comparison.png"
CHART_2_PATH = VIS_DIR / "02_sales_by_item.png"
CHART_3_PATH = VIS_DIR / "03_sales_by_payment_method.png"
CHART_4_PATH = VIS_DIR / "04_monthly_sales_trend.png"

COLOR_BEFORE = "#D95F02"
COLOR_AFTER = "#2B7BBA"
COLOR_BAR = "#2B7BBA"
COLOR_LINE = "#1B5E8A"


def extract_int_from_text(text: str, pattern: str, default: int = 0) -> int:
    """Extract an integer (with optional commas) using a regex pattern."""
    match = re.search(pattern, text)
    if not match:
        return default
    return int(match.group(1).replace(",", ""))


def extract_str_from_text(text: str, pattern: str, default: str = "N/A") -> str:
    """Extract a string value using a regex pattern."""
    match = re.search(pattern, text)
    return match.group(1).strip() if match else default


def load_log_metrics() -> dict:
    """Read cleaning and validation logs dynamically without hardcoding numbers."""
    cleaning_text = CLEANING_LOG_PATH.read_text(encoding="utf-8")
    validation_text = VALIDATION_REPORT_PATH.read_text(encoding="utf-8")

    return {
        "orig_dims": extract_str_from_text(cleaning_text, r"Original Dimensions\s*:\s*(.+)"),
        "clean_dims": extract_str_from_text(cleaning_text, r"Cleaned Dimensions\s*:\s*(.+)"),
        "rows_removed": extract_int_from_text(cleaning_text, r"Rows Removed\s*:\s*([\d,]+)"),
        "recovered_qty": extract_int_from_text(cleaning_text, r"Recovered Quantity\s*:\s*([\d,]+)"),
        "recovered_price": extract_int_from_text(
            cleaning_text, r"Recovered Price Per Unit\s*:\s*([\d,]+)"
        ),
        "recovered_total": extract_int_from_text(
            cleaning_text, r"Recovered Total Spent\s*:\s*([\d,]+)"
        ),
        "recovered_all": extract_int_from_text(
            cleaning_text, r"Total Values Recovered\s*:\s*([\d,]+)"
        ),
        "exact_dups_before": extract_int_from_text(
            validation_text, r"Exact Duplicates Before\s*:\s*([\d,]+)"
        ),
        "exact_dups_after": extract_int_from_text(
            validation_text, r"Exact Duplicates After\s*:\s*([\d,]+)"
        ),
        "dup_ids_before": extract_int_from_text(
            validation_text, r"Duplicate Transaction IDs Before\s*:\s*([\d,]+)"
        ),
        "dup_ids_after": extract_int_from_text(
            validation_text, r"Duplicate Transaction IDs After\s*:\s*([\d,]+)"
        ),
        "original_intact": extract_str_from_text(
            validation_text, r"Original File Intact \(root == data copy\):\s*(.+)"
        ),
        "arithmetic_mismatches": extract_int_from_text(
            validation_text, r"Arithmetic Mismatches\s*:\s*([\d,]+)"
        ),
    }


def plot_data_quality_comparison(comp_df: pd.DataFrame, output_path: Path) -> None:
    """Chart 1: Grouped horizontal bar chart of missing values before vs after."""
    df_plot = comp_df.iloc[::-1].reset_index(drop=True)  # Top-to-bottom column order
    y = range(len(df_plot))
    height = 0.36

    fig, ax = plt.subplots(figsize=(10, 6))
    bars_before = ax.barh(
        [i + height / 2 for i in y],
        df_plot["Missing_Before"],
        height=height,
        label="Before Cleaning (Blanks + Placeholders)",
        color=COLOR_BEFORE,
    )
    bars_after = ax.barh(
        [i - height / 2 for i in y],
        df_plot["Missing_After"],
        height=height,
        label="After Cleaning",
        color=COLOR_AFTER,
    )

    ax.set_yticks(list(y))
    ax.set_yticklabels(df_plot["Column"], fontsize=10)
    ax.set_xlabel("Number of Missing Values", fontsize=10)
    ax.set_title("Data Quality Comparison: Missing Values Before vs. After Cleaning", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right", frameon=True)
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    max_val = max(df_plot["Missing_Before"].max(), 1)
    ax.set_xlim(0, max_val * 1.15)

    for bar in bars_before:
        w = bar.get_width()
        ax.text(w + max_val * 0.01, bar.get_y() + bar.get_height() / 2, f"{int(w):,}", va="center", fontsize=8)
    for bar in bars_after:
        w = bar.get_width()
        ax.text(w + max_val * 0.01, bar.get_y() + bar.get_height() / 2, f"{int(w):,}", va="center", fontsize=8)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_sales_by_item(df_clean: pd.DataFrame, output_path: Path) -> tuple[pd.Series, int]:
    """Chart 2: Bar chart of total recorded sales by known Item."""
    valid_mask = df_clean["Item"].notna() & df_clean["Total Spent"].notna()
    excluded_count = int((~valid_mask).sum())
    sales_by_item = (
        df_clean.loc[valid_mask]
        .groupby("Item")["Total Spent"]
        .sum()
        .sort_values(ascending=False)
    )

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(sales_by_item.index, sales_by_item.values, color=COLOR_BAR, width=0.6)
    ax.set_title(
        f"Total Recorded Sales by Known Item\n(Excludes {excluded_count:,} records with missing Item or Total Spent)",
        fontsize=12,
        fontweight="bold",
    )
    ax.set_xlabel("Item", fontsize=10)
    ax.set_ylabel("Recorded Sales ($)", fontsize=10)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.xticks(rotation=25, ha="right")

    max_val = max(sales_by_item.max(), 1)
    ax.set_ylim(0, max_val * 1.12)
    for bar in bars:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h + max_val * 0.015,
            f"${h:,.0f}",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return sales_by_item, excluded_count


def plot_sales_by_payment_method(df_clean: pd.DataFrame, output_path: Path) -> tuple[pd.Series, int]:
    """Chart 3: Bar chart of recorded sales by known Payment Method."""
    valid_mask = df_clean["Payment Method"].notna() & df_clean["Total Spent"].notna()
    excluded_count = int((~valid_mask).sum())
    sales_by_pm = (
        df_clean.loc[valid_mask]
        .groupby("Payment Method")["Total Spent"]
        .sum()
        .sort_values(ascending=False)
    )

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    bars = ax.bar(sales_by_pm.index, sales_by_pm.values, color=COLOR_BAR, width=0.5)
    ax.set_title(
        f"Recorded Sales by Known Payment Method\n(Excludes {excluded_count:,} records with missing Payment Method or Total Spent)",
        fontsize=11.5,
        fontweight="bold",
    )
    ax.set_xlabel("Payment Method", fontsize=10)
    ax.set_ylabel("Recorded Sales ($)", fontsize=10)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    max_val = max(sales_by_pm.max(), 1)
    ax.set_ylim(0, max_val * 1.14)
    for bar in bars:
        h = bar.get_height()
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            h + max_val * 0.015,
            f"${h:,.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
        )

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return sales_by_pm, excluded_count


def plot_monthly_sales_trend(df_clean: pd.DataFrame, output_path: Path) -> tuple[pd.Series, int]:
    """Chart 4: Line chart of monthly recorded sales."""
    df_dates = df_clean.copy()
    df_dates["Transaction Date"] = pd.to_datetime(df_dates["Transaction Date"], errors="coerce")
    valid_mask = df_dates["Transaction Date"].notna() & df_dates["Total Spent"].notna()
    excluded_count = int((~valid_mask).sum())

    valid_df = df_dates.loc[valid_mask].copy()
    valid_df["YearMonth"] = valid_df["Transaction Date"].dt.to_period("M")
    monthly_sales = valid_df.groupby("YearMonth")["Total Spent"].sum().sort_index()
    month_labels = [str(m) for m in monthly_sales.index]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(month_labels, monthly_sales.values, marker="o", linewidth=2.2, color=COLOR_LINE)
    ax.set_title(
        f"Monthly Recorded Sales Trend\n(Excludes {excluded_count:,} records with missing Transaction Date or Total Spent)",
        fontsize=12,
        fontweight="bold",
    )
    ax.set_xlabel("Month", fontsize=10)
    ax.set_ylabel("Recorded Sales ($)", fontsize=10)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.xticks(rotation=35, ha="right")

    for x_idx, val in enumerate(monthly_sales.values):
        ax.text(x_idx, val + monthly_sales.max() * 0.015, f"${val:,.0f}", ha="center", va="bottom", fontsize=7.5)

    ax.set_ylim(0, monthly_sales.max() * 1.12 if len(monthly_sales) else 1)
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return monthly_sales, excluded_count


def build_final_report(
    df_clean: pd.DataFrame,
    comp_df: pd.DataFrame,
    log_metrics: dict,
    sales_by_item: pd.Series,
    item_excluded: int,
    sales_by_pm: pd.Series,
    pm_excluded: int,
    monthly_sales: pd.Series,
    monthly_excluded: int,
) -> str:
    """Assemble the 20-section automated final report from calculated metrics."""
    missing_before = int(comp_df["Missing_Before"].sum())
    missing_after = int(comp_df["Missing_After"].sum())
    genuine_before = int(comp_df["Genuine_Missing_Before"].sum())
    placeholders_before = int(comp_df["Placeholders_Before"].sum())
    placeholders_after = int(comp_df["Placeholders_After"].sum())
    reduction_pct = (
        ((missing_before - missing_after) / missing_before * 100) if missing_before > 0 else 0.0
    )

    valid_total_spent = df_clean["Total Spent"].dropna()
    total_recorded_sales = float(valid_total_spent.sum())
    avg_recorded_txn = float(valid_total_spent.mean()) if len(valid_total_spent) else 0.0
    median_recorded_txn = float(valid_total_spent.median()) if len(valid_total_spent) else 0.0
    recorded_sales_count = int(valid_total_spent.shape[0])
    missing_total_spent_count = int(df_clean["Total Spent"].isna().sum())

    lines: list[str] = []
    lines.append("=" * 80)
    lines.append("1. PROJECT TITLE")
    lines.append("=" * 80)
    lines.append("Data Cleaning & Reporting Automation (Cafe Sales Dataset)")
    lines.append("")

    lines.append("-" * 80)
    lines.append("2. OBJECTIVE")
    lines.append("-" * 80)
    lines.append(
        "Automate end-to-end data inspection, cleaning, validation, visual reporting, and "
        "summary generation using Python and pandas for reproducible analysis."
    )
    lines.append("")

    lines.append("-" * 80)
    lines.append("3. DATASET INFORMATION & 4. DIMENSIONS")
    lines.append("-" * 80)
    lines.append("Source Dataset      : data/dirty_cafe_sales.csv")
    lines.append("Cleaned Dataset     : data/cleaned_data.csv")
    lines.append(f"Original Dimensions : {log_metrics['orig_dims']}")
    lines.append(f"Cleaned Dimensions  : {log_metrics['clean_dims']}")
    lines.append(f"Original Intact     : {log_metrics['original_intact']}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("5-10. DATA CLEANING, MISSING VALUES, DUPLICATES & RECOVERY SUMMARY")
    lines.append("-" * 80)
    lines.append(f"Rows Removed (Exact Duplicates)  : {log_metrics['rows_removed']:,}")
    lines.append(f"Exact Duplicates (Before/After)  : {log_metrics['exact_dups_before']:,} / {log_metrics['exact_dups_after']:,}")
    lines.append(f"Duplicate Txn IDs (Before/After) : {log_metrics['dup_ids_before']:,} / {log_metrics['dup_ids_after']:,}")
    lines.append(f"Genuine Blanks Before Cleaning   : {genuine_before:,}")
    lines.append(f"ERROR/UNKNOWN Placeholders Before: {placeholders_before:,}")
    lines.append(f"Total Missing Before             : {missing_before:,}")
    lines.append(f"Total Missing After              : {missing_after:,}")
    lines.append(f"Missing-Value Reduction          : {reduction_pct:.2f}% ({missing_before - missing_after:,} values resolved)")
    lines.append(f"Remaining Placeholders After     : {placeholders_after:,}")
    lines.append(
        f"Mathematical Recoveries          : {log_metrics['recovered_all']:,} "
        f"(Quantity={log_metrics['recovered_qty']:,}, "
        f"Price Per Unit={log_metrics['recovered_price']:,}, "
        f"Total Spent={log_metrics['recovered_total']:,})"
    )
    lines.append(f"Arithmetic Mismatches (> $0.01)  : {log_metrics['arithmetic_mismatches']:,}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("11. DATA QUALITY COMPARISON BY COLUMN")
    lines.append("-" * 80)
    lines.append(comp_df.to_string(index=False))
    lines.append("")

    lines.append("-" * 80)
    lines.append("12. RECORDED SALES SUMMARY (CLEANED AVAILABLE RECORDS ONLY)")
    lines.append("-" * 80)
    lines.append(f"Transactions with Recorded Total Spent : {recorded_sales_count:,} of {len(df_clean):,}")
    lines.append(f"Transactions Missing Total Spent       : {missing_total_spent_count:,} (excluded, not treated as $0)")
    lines.append(f"Total Recorded Sales                   : ${total_recorded_sales:,.2f}")
    lines.append(f"Average Recorded Transaction           : ${avg_recorded_txn:,.2f}")
    lines.append(f"Median Recorded Transaction            : ${median_recorded_txn:,.2f}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("13. TOTAL RECORDED SALES BY ITEM")
    lines.append("-" * 80)
    lines.append(f"Excluded Records (missing Item or Total Spent): {item_excluded:,}")
    item_df = sales_by_item.reset_index()
    item_df.columns = ["Item", "Recorded_Sales"]
    item_df["Recorded_Sales"] = item_df["Recorded_Sales"].map(lambda x: f"${x:,.2f}")
    lines.append(item_df.to_string(index=False))
    lines.append("")

    lines.append("-" * 80)
    lines.append("14. RECORDED SALES BY PAYMENT METHOD")
    lines.append("-" * 80)
    lines.append(f"Excluded Records (missing Payment Method or Total Spent): {pm_excluded:,}")
    pm_df = sales_by_pm.reset_index()
    pm_df.columns = ["Payment_Method", "Recorded_Sales"]
    pm_df["Recorded_Sales"] = pm_df["Recorded_Sales"].map(lambda x: f"${x:,.2f}")
    lines.append(pm_df.to_string(index=False))
    lines.append("")

    lines.append("-" * 80)
    lines.append("15. MONTHLY RECORDED SALES SUMMARY")
    lines.append("-" * 80)
    lines.append(f"Excluded Records (missing Transaction Date or Total Spent): {monthly_excluded:,}")
    m_df = monthly_sales.reset_index()
    m_df.columns = ["Month", "Recorded_Sales"]
    m_df["Month"] = m_df["Month"].astype(str)
    m_df["Recorded_Sales"] = m_df["Recorded_Sales"].map(lambda x: f"${x:,.2f}")
    lines.append(m_df.to_string(index=False))
    lines.append("")

    lines.append("-" * 80)
    lines.append("16. RECORDS EXCLUDED FROM EACH BUSINESS ANALYSIS")
    lines.append("-" * 80)
    lines.append(f"- Overall Recorded Sales Summary : {missing_total_spent_count:,} excluded")
    lines.append(f"- Sales by Item                  : {item_excluded:,} excluded")
    lines.append(f"- Sales by Payment Method        : {pm_excluded:,} excluded")
    lines.append(f"- Monthly Sales Trend            : {monthly_excluded:,} excluded")
    lines.append("")

    lines.append("-" * 80)
    lines.append("17. DATA QUALITY LIMITATIONS")
    lines.append("-" * 80)
    loc_pct = float(comp_df.loc[comp_df["Column"] == "Location", "Missing_Percent_After"].iloc[0])
    pm_pct = float(comp_df.loc[comp_df["Column"] == "Payment Method", "Missing_Percent_After"].iloc[0])
    lines.append(
        f"- Unresolved missing values ({missing_after:,} cells) were intentionally preserved rather than "
        "fabricated, so sales totals reflect recorded sales rather than complete business revenue."
    )
    lines.append(
        f"- High missingness in Location ({loc_pct:.2f}%) and Payment Method ({pm_pct:.2f}%) limits "
        "channel-level completeness."
    )
    lines.append("")

    lines.append("-" * 80)
    lines.append("18. GENERATED VISUALIZATION FILES")
    lines.append("-" * 80)
    lines.append(f"- {CHART_1_PATH.as_posix()}")
    lines.append(f"- {CHART_2_PATH.as_posix()}")
    lines.append(f"- {CHART_3_PATH.as_posix()}")
    lines.append(f"- {CHART_4_PATH.as_posix()}")
    lines.append("")

    lines.append("-" * 80)
    lines.append("19. REPRODUCIBILITY INSTRUCTIONS")
    lines.append("-" * 80)
    lines.append("Run the entire pipeline from the project root with: python main.py")
    lines.append("")

    lines.append("-" * 80)
    lines.append("20. CONCLUSION")
    lines.append("-" * 80)
    lines.append(
        "Automating inspection, cleaning, validation, and reporting in Python eliminates "
        "repetitive manual spreadsheet work, enforces consistent rules, preserves the raw "
        "dataset, and makes every report and chart reproducible in seconds."
    )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    if not CLEANED_DATA_PATH.exists():
        raise FileNotFoundError(f"Cleaned dataset not found: {CLEANED_DATA_PATH}")
    if not COMPARISON_CSV_PATH.exists():
        raise FileNotFoundError(f"Comparison CSV not found: {COMPARISON_CSV_PATH}")

    VIS_DIR.mkdir(parents=True, exist_ok=True)
    FINAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    df_clean = pd.read_csv(CLEANED_DATA_PATH)
    comp_df = pd.read_csv(COMPARISON_CSV_PATH)
    log_metrics = load_log_metrics()

    plot_data_quality_comparison(comp_df, CHART_1_PATH)
    sales_by_item, item_excluded = plot_sales_by_item(df_clean, CHART_2_PATH)
    sales_by_pm, pm_excluded = plot_sales_by_payment_method(df_clean, CHART_3_PATH)
    monthly_sales, monthly_excluded = plot_monthly_sales_trend(df_clean, CHART_4_PATH)

    report_text = build_final_report(
        df_clean=df_clean,
        comp_df=comp_df,
        log_metrics=log_metrics,
        sales_by_item=sales_by_item,
        item_excluded=item_excluded,
        sales_by_pm=sales_by_pm,
        pm_excluded=pm_excluded,
        monthly_sales=monthly_sales,
        monthly_excluded=monthly_excluded,
    )
    FINAL_REPORT_PATH.write_text(report_text, encoding="utf-8")

    print("=== Step 4: Automated Reporting & Visualizations Complete ===")
    print(f"Total Recorded Sales : ${df_clean['Total Spent'].sum():,.2f} (from {df_clean['Total Spent'].notna().sum():,} records)")
    print(f"Charts Generated     : 4 PNG files in {VIS_DIR.as_posix()}/")
    print(f"Final Report Saved   : {FINAL_REPORT_PATH.as_posix()}")


if __name__ == "__main__":
    main()
