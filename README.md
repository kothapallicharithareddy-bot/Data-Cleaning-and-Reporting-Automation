# Data Cleaning and Reporting Automation

## Objective
Automate data inspection, cleaning, validation, visual reporting, and summary generation using Python. This project demonstrates how a reproducible script-based pipeline handles missing values, invalid placeholders, duplicates, and type conversions while preserving raw source data.

## Dataset
- **Source File:** `dirty_cafe_sales.csv` (copied to `data/dirty_cafe_sales.csv` as raw input; root file remains untouched)
- **Dimensions:** `10,000` rows × `8` columns
- **Columns:**
  - `Transaction ID`
  - `Item`
  - `Quantity`
  - `Price Per Unit`
  - `Total Spent`
  - `Payment Method`
  - `Location`
  - `Transaction Date`

## Tools and Libraries
- **Python 3**
- **pandas** (`pandas>=2.0.0`) — data loading, inspection, cleaning, validation, and aggregation
- **matplotlib** (`matplotlib>=3.7.0`) — automated chart generation

## Project Structure
```text
Data-Cleaning-and-Reporting-Automation/
├── dirty_cafe_sales.csv
├── data/
│   ├── dirty_cafe_sales.csv
│   └── cleaned_data.csv
├── reports/
│   ├── 01_data_inspection_report.txt
│   ├── 02_cleaning_log.txt
│   ├── 03_data_validation_report.txt
│   ├── 04_automated_final_report.txt
│   └── data_quality_comparison.csv
├── visualizations/
│   ├── 01_data_quality_comparison.png
│   ├── 02_sales_by_item.png
│   ├── 03_sales_by_payment_method.png
│   └── 04_monthly_sales_trend.png
├── step1_inspection.py
├── step2_cleaning.py
├── step3_validation.py
├── step4_reporting.py
├── main.py
├── requirements.txt
└── README.md
```

## Data Cleaning Workflow
1. **Missing Values & Placeholders:** Blank/whitespace-only cells and non-informative placeholders (`ERROR`, `UNKNOWN`) are converted to `NaN` so they do not distort counts or financial totals.
2. **Duplicate Handling:** Confirmed exact duplicate rows are checked and removed safely; `Transaction ID` duplicates are audited separately without deleting potentially conflicting records.
3. **Data Type Conversion:** `Quantity`, `Price Per Unit`, and `Total Spent` are safely converted to numeric types (`errors="coerce"`), and `Transaction Date` is parsed to `datetime` and exported as `YYYY-MM-DD`.
4. **Categorical Standardization:** Leading/trailing whitespace and spacing/casing in `Item`, `Payment Method`, and `Location` are standardized without inventing categories.
5. **Mathematical Recovery:** Missing `Quantity`, `Price Per Unit`, or `Total Spent` values are recovered using `Total Spent = Quantity × Price Per Unit` **only** when exactly one of the three fields is missing and the other two are valid positive numbers.
6. **Preservation of Unresolved Missing Values:** Non-recoverable fields (`Transaction ID`, `Item`, `Payment Method`, `Location`, `Transaction Date`, and multi-missing financial rows) remain missing rather than being filled with arbitrary averages or zeros.
7. **Validation:** The cleaned dataset is compared against the raw input to verify missing-value reductions, zero remaining placeholders, zero arithmetic mismatches, and byte-for-byte preservation of the original root CSV.

## Automated Reports
- `reports/01_data_inspection_report.txt` — initial data profile, missing/placeholder counts, duplicates, numeric/date checks, and category frequencies.
- `reports/02_cleaning_log.txt` — step-by-step cleaning actions, recovery counts, and explanations.
- `reports/03_data_validation_report.txt` — before-and-after validation checks and original file integrity verification.
- `reports/data_quality_comparison.csv` — machine-readable column-level comparison of missing values and placeholders.
- `reports/04_automated_final_report.txt` — comprehensive final summary combining data quality metrics and recorded sales analyses.

## Visualizations
1. `visualizations/01_data_quality_comparison.png` — grouped horizontal bar chart comparing missing values before and after cleaning by column.
2. `visualizations/02_sales_by_item.png` — bar chart of total recorded sales by known `Item` (sorted highest to lowest; excludes records missing `Item` or `Total Spent`).
3. `visualizations/03_sales_by_payment_method.png` — bar chart of recorded sales by known `Payment Method` (excludes records missing `Payment Method` or `Total Spent`).
4. `visualizations/04_monthly_sales_trend.png` — line chart of monthly recorded sales across 2023 (excludes records missing `Transaction Date` or `Total Spent`).

## How to Run
1. Open the project folder:
   ```bash
   cd Data-Cleaning-and-Reporting-Automation
   ```
2. Install dependencies:
   ```bash
   python -m pip install -r requirements.txt
   ```
3. Run the entire workflow:
   ```bash
   python main.py
   ```
   This single command runs all four scripts in order (`step1_inspection.py` → `step2_cleaning.py` → `step3_validation.py` → `step4_reporting.py`) and regenerates the cleaned dataset, validation reports, final report, and all four charts.

## Results
- **Original & Cleaned Dimensions:** `10,000` rows × `8` columns (`0` rows removed)
- **Missing Values Before Cleaning:** `10,082` (`6,826` genuine blanks + `3,256` `ERROR`/`UNKNOWN` placeholders)
- **Missing Values After Cleaning:** `8,684` (`0` remaining `ERROR`/`UNKNOWN` placeholders)
- **Values Recovered Mathematically:** `1,398` (`Quantity`: `441`, `Price Per Unit`: `495`, `Total Spent`: `462`)
- **Missing-Value Reduction:** `13.87%`
- **Duplicates:** `0` exact duplicate rows and `0` duplicate `Transaction ID`s
- **Recorded Sales Summary:** `$88,952.00` across `9,960` transactions with a valid `Total Spent` (`40` records missing `Total Spent` excluded)

## Limitations
- Incomplete records are retained rather than fabricated, so `8,684` missing values remain in the cleaned dataset (notably in `Location` at `39.61%` and `Payment Method` at `31.78%`).
- Reported sales figures represent **recorded sales** from available non-missing records rather than necessarily complete business revenue.

## Conclusion
Automating data cleaning, validation, and reporting in Python replaces repetitive manual spreadsheet work with a fast, consistent, and fully reproducible workflow.
