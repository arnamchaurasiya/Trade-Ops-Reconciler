# Trade Ops Reconciler

### Automated Financial Trade Reconciliation & Exception Engine

[![Live Demo](https://img.shields.io/badge/Live%20Demo-trade--ops--reconciler.streamlit.app-FF4B4B?style=flat&logo=streamlit&logoColor=white)](https://trade-ops-reconciler-app.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![SQLite](https://img.shields.io/badge/SQLite-3.39+-003B57?style=flat&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Excel](https://img.shields.io/badge/Excel-openpyxl-217346?style=flat&logo=microsoftexcel&logoColor=white)](https://openpyxl.readthedocs.io/)
[![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=flat&logo=githubactions&logoColor=white)](.github/workflows/daily_recon.yml)
[![Unit Tests](https://img.shields.io/badge/Tests-7%20Passed-brightgreen?style=flat)](tests/test_recon.py)
[![Domain](https://img.shields.io/badge/Domain-FinTech%20%7C%20Data%20Pipeline-1F4E79?style=flat)](#key-engineering-highlights)

An automated End-of-Day (EOD) financial reconciliation engine built with **Python**, **SQLite**, **GitHub Actions**, and **Streamlit**. The system ingests dual trade feeds (internal OMS/EMS blotters and external broker execution reports), enforces schema validation, computes discrepancies via indexed SQL views, and outputs structured audit logs and multi-tab Excel reports.

---

> 🚀 **Live Interactive Web Application**: **[https://trade-ops-reconciler-app.streamlit.app/](https://trade-ops-reconciler-app.streamlit.app/)**
>
> Upload custom CSV execution feeds or run against sample data, configure price variance tolerances dynamically, inspect break classifications, and export formatted multi-tab workbooks directly from the browser.

---

## 📸 Dashboard Preview

![Trade Reconciliation Preview](img.png)

The reporting engine programmatically generates a 3-tab workbook ([`reconciliation_report.xlsx`](reconciliation_report.xlsx)):
1. **Executive Summary**: Aggregated KPI metrics, break severity breakdown, and sign-off block.
2. **Recon Details**: Side-by-side trade blotter with computed variances, accounting formats (`$#,##0.00`), freeze panes, and auto-filters.
3. **Exception Tracker**: Rule-driven break queue mapped to resolution actions, severity SLAs, and status tracking.

---

## ⚙️ Key Engineering Highlights

| Engineering Area | Implementation Details | Core File Reference |
| :--- | :--- | :--- |
| **ETL & Schema Validation** | Validates incoming dual-feed CSV schemas, enforces integrity constraints, builds `TradeID` indexes (`idx_internal_tradeid`), and loads data into SQLite. | [`scripts/load_to_db.py`](scripts/load_to_db.py) |
| **SQL Analytical Views** | Compiles reusable native SQLite views (`v_trade_reconciliation`, `v_recon_summary`) using `FULL OUTER JOIN`, `CASE WHEN`, and conditional aggregations. | [`scripts/reconcile_trades.sql`](scripts/reconcile_trades.sql) |
| **Reconciliation & Tolerance Engine** | Executes configurable dual-feed matching via CLI flags (`--tolerance`, `--summary-only`), calculates notional exposure, and exports formatted `openpyxl` workbooks. | [`trade-recon-tool.py`](trade-recon-tool.py) |
| **Automated Unit Testing** | Regression suite (`unittest`) covering exact matches, tolerance thresholds, partial fills, missing records, and SQL view integrity. | [`tests/test_recon.py`](tests/test_recon.py) |
| **CI/CD Batch Automation** | GitHub Actions workflow automating scheduled weekday EOD batch runs and regression test execution. | [`.github/workflows/daily_recon.yml`](.github/workflows/daily_recon.yml) |
| **Structured Audit Logging** | Dual-sink Python `logging` pipeline streaming timestamped run metrics to `stdout` and persistent log files with UTF-8 compatibility. | [`logs/recon_audit.log`](logs/recon_audit.log) |

---

## 🏗️ System Architecture & Data Flow

```text
┌───────────────────────────────────┐          ┌───────────────────────────────────┐
│     Internal OMS / EMS Blotter    │          │    Broker Execution Report Feed   │
│     data/internal_trades.csv      │          │     data/broker_trades.csv        │
└─────────────────┬─────────────────┘          └─────────────────┬─────────────────┘
                  │                                              │
                  └───────────────────────┬──────────────────────┘
                                          │
                                          ▼
                             [scripts/load_to_db.py]
- Validates Schemas & Integrity Constraints
- Populates SQLite Database (trades.db)
- Indexes Tables on TradeID (idx_internal_tradeid)
- Compiles SQL Views (scripts/reconcile_trades.sql)
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
     [trade-recon-tool.py (CLI)]                         [app.py (Web App)]
- Dual-Feed Outer Join & Tolerance                  • Interactive Streamlit Dashboard
- Exposure & Variance Computation                   • Custom CSV Upload & Broker Filter
- Audit Logging (logs/recon_audit.log)              • Live Cloud Deploy on Streamlit
                  │                                               │
                  └───────────────────────┬───────────────────────┘
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
       [Database SQL Views]                          [reconciliation_report.xlsx]
- v_trade_reconciliation                      • Tab 1: Executive Dashboard & KPIs
- v_recon_summary                             • Tab 2: Reconciled Trade Blotter
                                              • Tab 3: Exception Tracker
```

---

## 🧰 Tech Stack

| Layer | Technologies Used | Purpose |
| :--- | :--- | :--- |
| **Web Interface** | Streamlit | Interactive dashboard with live filtering, metrics, and report export |
| **Core Engine** | Python 3.10+ | ETL orchestration, reconciliation business logic, and CLI tooling |
| **Data & Reporting** | `pandas`, `openpyxl` | DataFrame transformation and programmatic Excel report generation |
| **Database Layer** | SQLite 3.39+ | Indexed relational storage, `FULL OUTER JOIN`, and analytical SQL views |
| **Observability** | Python `logging` | Timestamped audit trail written to console and persistent log files |
| **CI/CD** | GitHub Actions | Scheduled weekday EOD batch execution and automated test runs |
| **Testing** | Python `unittest` | Automated verification of edge cases, tolerances, and SQL view accuracy |

---

## 📂 Project Structure

```text
Trade-Ops-Reconciler/
├── .github/
│   └── workflows/
│       └── daily_recon.yml          # GitHub Actions scheduled EOD CI/CD pipeline
├── data/
│   ├── internal_trades.csv          # Internal OMS/EMS trade execution blotter
│   └── broker_trades.csv            # Counterparty broker trade execution report
├── scripts/
│   ├── load_to_db.py                # Ingestion pipeline, schema validation & indexing
│   └── reconcile_trades.sql         # Production SQL views (v_trade_reconciliation, v_recon_summary)
├── logs/
│   └── recon_audit.log              # Persistent audit log with timestamps and run metrics
├── tests/
│   └── test_recon.py                # Automated unit test suite (7 tests)
├── app.py                           # Streamlit web dashboard application
├── trade-recon-tool.py              # Core reconciliation CLI engine & Excel builder
├── reconciliation_report.xlsx       # Generated 3-tab reconciliation output
├── requirements.txt                 # Project dependencies
├── README.md                        # System documentation & SQL reference
└── img.png                          # Dashboard preview graphic
```

---

## 🚀 Quick Start Guide

### 1. Setup Environment
```powershell
# Windows (PowerShell)
pip install -r requirements.txt

# Linux / macOS
pip3 install -r requirements.txt
```

### 2. Run the Web Dashboard
```powershell
streamlit run app.py
```
*(Or open the live deployment at [trade-ops-reconciler-app.streamlit.app](https://trade-ops-reconciler-app.streamlit.app/))*

### 3. Ingest Data & Compile SQL Views
```powershell
python scripts/load_to_db.py
```

### 4. Execute the Reconciliation CLI
```powershell
python trade-recon-tool.py
```

#### CLI Options:
```powershell
# Configure price variance tolerance (e.g., $0.05)
python trade-recon-tool.py --tolerance 0.05

# Print run metrics to stdout without generating Excel output
python trade-recon-tool.py --summary-only

# Override default database and report output paths
python trade-recon-tool.py --db path/to/trades.db --output path/to/report.xlsx
```

### 5. Run Automated Tests
```powershell
python -m unittest discover tests
```

---

## 📋 Exception Classification & Routing Rules

The engine categorizes every non-matching trade into one of four deterministic exception states with mapped SLA routing:

| Exception State | Trigger Condition | Automated Action Mapping | Routing Target | SLA |
| :--- | :--- | :--- | :--- | :--- |
| **Missing Internally** | Present in broker feed, absent in OMS | Flag unbooked fill; require manual OMS booking verification | Front Office / Trading Desk | **< 15 mins** |
| **Missing at Broker** | Present in OMS, absent in broker feed | Trigger FIX drop-copy check and broker fill verification | Broker Trade Operations | **30 mins** |
| **Price Mismatch** | `ABS(Internal_Price - Broker_Price) > tolerance` | Flag price variance and generate amendment request | Broker Support / Trading Desk | **1 hour** |
| **Quantity Mismatch** | `Internal_Qty != Broker_Qty` | Flag partial fill allocation discrepancy for reconciliation | Middle Office / Clearing | **1 hour** |

---

## 🔍 SQL Analytical Views & Sample Queries

Connect to `trades.db` via SQLite CLI, DBeaver, or Python to query the compiled views directly:

### 1. Daily Reconciliation Summary KPIs
```sql
SELECT Total_Unique_Trades, Matched_Count, Total_Breaks_Count, Match_Rate_Pct, Total_Break_Notional_Diff FROM v_recon_summary;
```

### 2. Active Breaks Ranked by Financial Exposure ($)
```sql
SELECT TradeID, TradeDate, Ticker, Broker, Status, Notional_Diff, Discrepancy_Reason FROM v_trade_reconciliation WHERE Status != 'Match' ORDER BY Notional_Diff DESC;
```

### 3. Unbooked Broker Trades (Missing Internally)
```sql
SELECT TradeID, TradeDate, Ticker, Side, Broker_Qty, Broker_Price, Broker_Notional, Broker FROM v_trade_reconciliation WHERE Status = 'Missing Internally';
```

### 4. Broker-Specific Exception Lookup
```sql
SELECT TradeID, Ticker, Side, Internal_Price, Broker_Price, Price_Diff, Discrepancy_Reason FROM v_trade_reconciliation WHERE Broker = 'Goldman Sachs' AND Status != 'Match';
```

---

## 📊 Sample Reconciliation Output

| TradeID | Internal Ticker | Internal Qty | Internal Price | Broker Ticker | Broker Qty | Broker Price | Status | Exposure ($) | Routed Action |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :--- |
| **1001** | AAPL | 100 | $190.00 | AAPL | 100 | $190.00 | **Match** | $0.00 | None (Reconciled) |
| **1002** | GOOG | 50 | $2,750.00 | GOOG | 50 | $2,750.00 | **Match** | $0.00 | None (Reconciled) |
| **1003** | MSFT | 75 | $345.00 | MSFT | 75 | $340.00 | **Price Mismatch** | $375.00 | Request price amend from Goldman Sachs |
| **1004** | TSLA | 40 | $720.00 | TSLA | 40 | $720.00 | **Match** | $0.00 | None (Reconciled) |
| **1005** | AMZN | 60 | $3,345.00 | — | — | — | **Missing at Broker** | $200,700.00 | Check FIX feed; verify fill status with HSBC |
| **1006** | NVDA | 30 | $950.00 | NVDA | 25 | $950.00 | **Qty Mismatch** | $4,750.00 | Check partial fill allocation with Morgan Stanley |
| **1007** | — | — | — | META | 80 | $370.00 | **Missing Internally** | $29,600.00 | Escalate unbooked Barclays fill to FO |
