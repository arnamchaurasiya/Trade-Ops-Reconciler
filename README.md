# Trade Ops Reconciler

### Institutional Trade Reconciliation & Exception Management Engine

[![Live Demo](https://img.shields.io/badge/Live%20Demo-trade--ops--reconciler.streamlit.app-FF4B4B?style=flat&logo=streamlit&logoColor=white)](https://trade-ops-reconciler-app.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![SQLite](https://img.shields.io/badge/SQLite-3.39+-003B57?style=flat&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Excel](https://img.shields.io/badge/Excel-openpyxl-217346?style=flat&logo=microsoftexcel&logoColor=white)](https://openpyxl.readthedocs.io/)
[![CI/CD](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?style=flat&logo=githubactions&logoColor=white)](.github/workflows/daily_recon.yml)
[![Unit Tests](https://img.shields.io/badge/Tests-7%20Passed-brightgreen?style=flat)](tests/test_recon.py)
[![Domain](https://img.shields.io/badge/Domain-Trade%20Operations%20%7C%20Middle%20Office-1F4E79?style=flat)](#-target-role-alignment-trade-operations-analyst)

An enterprise-grade financial trade operations platform built with **Python**, **SQL**, **Excel**, and **Streamlit** to automate End-of-Day (EOD) trade matching between internal Order Management Systems (OMS/EMS) and external broker execution reports.

Designed specifically for **Trade Operations Analysts**, **Middle Office teams**, and **Clearing & Settlement workflows** to mitigate operational risk, eliminate unbooked trade exposures, and enforce institutional Standard Operating Procedures (SOP).

---

> 🚀 **Live Interactive Web Application**: **[https://trade-ops-reconciler-app.streamlit.app/](https://trade-ops-reconciler-app.streamlit.app/)**
>
> Try the live dashboard directly in your browser: upload custom trade execution CSVs or use sample data, adjust price variance tolerances interactively, inspect the SOP checklist, and download the multi-tab formatted Excel report.

---

## 📸 Dashboard Preview

![Trade Reconciliation Preview](img.png)

The tool generates a production 3-tab workbook ([`reconciliation_report.xlsx`](reconciliation_report.xlsx)):
1. **Executive Summary**: KPI metric cards, breakdown by break severity, and operations supervisor sign-off block.
2. **Recon Details**: Granular trade-by-trade blotter with side-by-side attributes, difference calculations, accounting formatting (`$#,##0.00`), freeze panes, and filter toggles.
3. **Exception Checklist & SOP**: Action-oriented tracker pre-populated with specific escalation steps, assigned analyst fields, and resolution status workflows.

---

## 🎯 Target Role Alignment (Trade Operations Analyst)

This project is tailored directly to the core competencies expected of a **Trade Operations Analyst** (e.g. at quantitative trading firms like Zanskar):

| JD Requirement / Responsibility | How This Tool Demonstrates It | Core File Reference |
| :--- | :--- | :--- |
| **Trade Processing & Reconciliation Checks** | Performs automated dual-feed matching on `TradeID`, detects price/quantity variances, identifies missing/unbooked trades, and calculates total financial break exposure. | [`trade-recon-tool.py`](trade-recon-tool.py) |
| **SQL Queries (Read & Run)** | Pre-compiled native SQLite views (`v_trade_reconciliation`, `v_recon_summary`) using `FULL OUTER JOIN`, `CASE WHEN`, conditional aggregations, and indexed joins. | [`scripts/reconcile_trades.sql`](scripts/reconcile_trades.sql) |
| **Spreadsheets (Excel) for Tracking & Reporting** | Generates institutional multi-tab Excel reports using `openpyxl` with dynamic KPI cards, conditional formatting, accounting styles, and column auto-fitting. | [`trade-recon-tool.py`](trade-recon-tool.py) |
| **Follow Checklists, SOPs & Incident Escalation** | Generates an automated **Exception Checklist & SOP** with concrete operational actions (e.g., FIX feed check, broker price amend request, FO desk escalation). | [`README.md#sop-escalation-matrix`](#📋-trade-operations-sop--escalation-matrix) |
| **Maintain Logs, Trackers & Audit Trails** | Dual-destination structured logging (`logging` module) to console and [`logs/recon_audit.log`](logs/recon_audit.log) with run-level metrics and Windows console UTF-8 support. | [`logs/recon_audit.log`](logs/recon_audit.log) |
| **Attention to Detail & QA Testing** | Comprehensive automated unit test suite (`unittest`) covering exact matches, tolerance thresholds, partial fills, and SQL view integrity. | [`tests/test_recon.py`](tests/test_recon.py) |

---

## 🏗️ System Architecture & Workflow

```
┌───────────────────────────────────┐          ┌───────────────────────────────────┐
│     Internal OMS / EMS Blotter    │          │    Broker Execution Report Feed   │
│     data/internal_trades.csv      │          │     data/broker_trades.csv        │
└─────────────────┬─────────────────┘          └─────────────────┬─────────────────┘
                  │                                              │
                  └───────────────────────┬──────────────────────┘
                                          │
                                          ▼
                             [scripts/load_to_db.py]
                        • Validates Schemas & Integrity Constraints
                        • Populates SQLite Database (trades.db)
                        • Indexes Tables on TradeID (idx_internal_tradeid)
                        • Compiles SQL Views (scripts/reconcile_trades.sql)
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
     [trade-recon-tool.py (CLI)]                         [app.py (Web App)]
     • Dual-Feed Outer Join & Tolerance                  • Interactive Streamlit Dashboard
     • Exposure & Variance Computation                   • Custom CSV Upload & Broker Filter
     • Audit Logging (logs/recon_audit.log)              • Live Cloud Deploy on Streamlit
                  │                                               │
                  └───────────────────────┬───────────────────────┘
                                          │
                  ┌───────────────────────┴───────────────────────┐
                  ▼                                               ▼
       [Database SQL Views]                          [reconciliation_report.xlsx]
       • v_trade_reconciliation                      • Tab 1: Executive Dashboard & KPIs
       • v_recon_summary                             • Tab 2: Reconciled Trade Blotter
                                                     • Tab 3: Exception Checklist & SOP
```

---

## 🧰 Tech Stack

| Layer | Technologies Used | Description |
| :--- | :--- | :--- |
| **Web Dashboard** | Streamlit | Cloud-hosted interactive dashboard with live filtering, charts, and Excel download |
| **Programming Language** | Python 3.10+ | Core ETL, reconciliation rules, variance calculations, and CLI automation |
| **Libraries** | `pandas`, `openpyxl` | Ingestion, data manipulation, accounting formatting, and workbook generation |
| **Database & SQL** | SQLite 3.39+ | Dual-table indexed storage, `FULL OUTER JOIN`, and production SQL analytical views |
| **Logging & Audit** | Python `logging` | Timestamped operational audit trail written to both stdout and persistent log files |
| **CI/CD & Automation** | GitHub Actions | Scheduled EOD weekday batch runs and automated regression testing |
| **Quality Assurance** | Python `unittest` | 7 unit tests verifying edge cases, tolerances, and database integrity |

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
│   ├── load_to_db.py                # Ingestion pipeline, schema validation & index creation
│   └── reconcile_trades.sql         # Production SQL views (v_trade_reconciliation, v_recon_summary)
├── logs/
│   └── recon_audit.log              # Operational audit log with timestamps and run metrics
├── tests/
│   └── test_recon.py                # Automated unit test suite (7 tests)
├── app.py                           # Streamlit web dashboard application
├── trade-recon-tool.py              # Core reconciliation CLI engine and multi-tab Excel builder
├── reconciliation_report.xlsx       # Output: 3-tab institutional Excel report
├── requirements.txt                 # Dependencies for local setup & cloud deployment
├── README.md                        # Documentation, SOP matrix, and analyst SQL cheat sheet
└── img.png                          # Dashboard preview graphic
```

---

## 🚀 Quick Start Guide

### 1. Prerequisites & Environment Setup
Clone the repository and install dependencies:
```powershell
# Windows (PowerShell)
pip install -r requirements.txt

# Linux / macOS
pip3 install -r requirements.txt
```

### 2. Launch the Interactive Web Dashboard
Run the web application locally:
```powershell
streamlit run app.py
```
*(Or open the hosted live demo at [trade-ops-reconciler-app.streamlit.app](https://trade-ops-reconciler-app.streamlit.app/))*

### 3. Ingest Data & Initialize SQL Views
Validates CSV records, loads data into indexed SQLite tables, and compiles SQL views:
```powershell
python scripts/load_to_db.py
```

### 4. Run EOD Trade Reconciliation Engine (CLI)
Executes trade matching, logs operational metrics, and generates [`reconciliation_report.xlsx`](reconciliation_report.xlsx):
```powershell
python trade-recon-tool.py
```

#### Advanced CLI Flags:
```powershell
# Specify a price tolerance (e.g. $0.05 for rounding/fee variance)
python trade-recon-tool.py --tolerance 0.05

# Output operational run metrics to console without regenerating the Excel file
python trade-recon-tool.py --summary-only

# Custom database or output target paths
python trade-recon-tool.py --db path/to/trades.db --output path/to/report.xlsx
```

### 5. Run Automated Test Suite
```powershell
python -m unittest discover tests
```

---

## 📋 Trade Operations SOP & Escalation Matrix

When an exception is identified in the **Exception Checklist & SOP** sheet, analysts follow this standard protocol:

| Exception Category | Root Cause Example | Immediate Action Required | Escalation Target | SLA |
| :--- | :--- | :--- | :--- | :--- |
| **Missing Internally** | Broker fill unbooked in OMS | **URGENT**: Cross-check blotter with executing trader. Confirm trade validity and manually book ticket into OMS to eliminate unhedged delta risk. | Front Office Desk / Head of Trading | **Immediate (< 15 mins)** |
| **Missing at Broker** | Internal order missing broker confirm | Verify FIX drop-copy logs. Contact broker operations to determine if the order was executed, cancelled, or held. | Broker Trade Operations | **30 mins** |
| **Price Mismatch** | Limit order rounding / broker ticket error | Check trader blotter timestamp vs market tape. Request trade amendment or price adjustment from broker if incorrect. | Broker Trade Support / Trading Desk | **1 hour** |
| **Quantity Mismatch** | Partial fill allocation discrepancy | Verify sub-account allocation instructions. Request corrected broker confirmation matching internal allocations. | Middle Office / Clearing Operations | **1 hour** |

---

## 🔍 SQL Query Library for Operations Analysts

Operations analysts can connect directly to `trades.db` using SQLite CLI, DBeaver, or Python to run ad-hoc operational queries:

### 1. Daily Reconciliation Summary KPIs
```sql
SELECT 
    Total_Unique_Trades, 
    Matched_Count, 
    Total_Breaks_Count, 
    Match_Rate_Pct, 
    Total_Break_Notional_Diff 
FROM v_recon_summary;
```

### 2. Active Breaks Sorted by Financial Exposure ($)
```sql
SELECT 
    TradeID, 
    TradeDate, 
    Ticker, 
    Broker, 
    Status, 
    Notional_Diff, 
    Discrepancy_Reason
FROM v_trade_reconciliation
WHERE Status != 'Match'
ORDER BY Notional_Diff DESC;
```

### 3. High-Risk Unbooked Broker Trades (Missing Internally)
```sql
SELECT 
    TradeID, 
    TradeDate, 
    Ticker, 
    Side, 
    Broker_Qty, 
    Broker_Price, 
    Broker_Notional, 
    Broker
FROM v_trade_reconciliation
WHERE Status = 'Missing Internally';
```

### 4. Counterparty Inquiry List for a Specific Broker
```sql
SELECT 
    TradeID, 
    Ticker, 
    Side, 
    Internal_Price, 
    Broker_Price, 
    Price_Diff, 
    Discrepancy_Reason
FROM v_trade_reconciliation
WHERE Broker = 'Goldman Sachs' AND Status != 'Match';
```

---

## 📊 Baseline Sample Reconciliation Dataset

| TradeID | Internal Ticker | Internal Qty | Internal Price | Broker Ticker | Broker Qty | Broker Price | Status | Exposure ($) | Action Required |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :--- |
| **1001** | AAPL | 100 | $190.00 | AAPL | 100 | $190.00 | **Match** | $0.00 | None (Reconciled) |
| **1002** | GOOG | 50 | $2,750.00 | GOOG | 50 | $2,750.00 | **Match** | $0.00 | None (Reconciled) |
| **1003** | MSFT | 75 | $345.00 | MSFT | 75 | $340.00 | **Price Mismatch** | $375.00 | Request price amend from Goldman Sachs |
| **1004** | TSLA | 40 | $720.00 | TSLA | 40 | $720.00 | **Match** | $0.00 | None (Reconciled) |
| **1005** | AMZN | 60 | $3,345.00 | — | — | — | **Missing at Broker** | $200,700.00 | Check FIX feed; verify fill status with HSBC |
| **1006** | NVDA | 30 | $950.00 | NVDA | 25 | $950.00 | **Qty Mismatch** | $4,750.00 | Check partial fill allocation with Morgan Stanley |
| **1007** | — | — | — | META | 80 | $370.00 | **Missing Internally** | $29,600.00 | **URGENT**: Escalate unbooked Barclays fill to FO |