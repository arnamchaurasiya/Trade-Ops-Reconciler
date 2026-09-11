import os
import sys
import io
import sqlite3
import pandas as pd
import streamlit as st
from datetime import datetime

# Set page layout & metadata
st.set_page_config(
    page_title="Trade Ops Reconciler",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import backend engine
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

import importlib
recon_module = importlib.import_module("trade-recon-tool")
reconcile_trades = recon_module.reconcile_trades
build_excel_report = recon_module.build_excel_report


# -----------------------------------------------------------------------------
# Custom Styling
# -----------------------------------------------------------------------------
st.markdown("""
<style>
    .metric-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 16px;
        text-align: center;
        box-shadow: 0 1px 3px rgba(0,0,0,0.05);
    }
    .metric-label {
        font-size: 0.85rem;
        font-weight: 600;
        color: #64748B;
        text-transform: uppercase;
    }
    .metric-val {
        font-size: 1.8rem;
        font-weight: 700;
        color: #1E293B;
        margin-top: 4px;
    }
    .status-badge-match {
        background-color: #D4EDDA;
        color: #155724;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: 600;
    }
    .status-badge-mismatch {
        background-color: #F8D7DA;
        color: #721C24;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: 600;
    }
    .status-badge-missing {
        background-color: #FFF3CD;
        color: #856404;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Sidebar Configuration
# -----------------------------------------------------------------------------
st.sidebar.title("⚖️ Trade Ops Reconciler")
st.sidebar.caption("Institutional EOD Reconciliation Engine")
st.sidebar.markdown("---")

data_source = st.sidebar.radio(
    "Data Source",
    ["Use Baseline Sample Data", "Upload Custom CSV Feeds"],
    index=0
)

tolerance = st.sidebar.slider(
    "Price Variance Tolerance ($)",
    min_value=0.00,
    max_value=1.00,
    value=0.00,
    step=0.01,
    help="Allowable price difference between internal and broker records before flagging as a break."
)

st.sidebar.markdown("---")
st.sidebar.info(
    "**Operational Checklist**:\n"
    "- 1. Review Executive KPIs\n"
    "- 2. Investigate flagged breaks in Blotter\n"
    "- 3. Follow SOP actions in Exception tab\n"
    "- 4. Export audit Excel report"
)


# -----------------------------------------------------------------------------
# Data Loading & Ingestion
# -----------------------------------------------------------------------------
@st.cache_data
def load_baseline_data():
    internal_path = os.path.join(BASE_DIR, 'data', 'internal_trades.csv')
    broker_path = os.path.join(BASE_DIR, 'data', 'broker_trades.csv')
    int_df = pd.read_csv(internal_path)
    brk_df = pd.read_csv(broker_path)
    return int_df, brk_df

if data_source == "Use Baseline Sample Data":
    internal_df, broker_df = load_baseline_data()
else:
    up_internal = st.sidebar.file_uploader("Internal OMS Trades CSV", type=['csv'])
    up_broker = st.sidebar.file_uploader("Broker Execution CSV", type=['csv'])
    if up_internal and up_broker:
        internal_df = pd.read_csv(up_internal)
        broker_df = pd.read_csv(up_broker)
    else:
        st.warning("Please upload both `internal_trades.csv` and `broker_trades.csv` in the sidebar to proceed.")
        st.stop()


# Load into temporary in-memory SQLite DB
conn = sqlite3.connect(":memory:")
internal_df.to_sql("internal_trades", conn, if_exists="replace", index=False)
broker_df.to_sql("broker_trades", conn, if_exists="replace", index=False)

# Compile views from SQL script
sql_script_path = os.path.join(BASE_DIR, 'scripts', 'reconcile_trades.sql')
if os.path.exists(sql_script_path):
    with open(sql_script_path, 'r', encoding='utf-8') as f:
        conn.executescript(f.read())


# -----------------------------------------------------------------------------
# Core Reconciliation Execution
# -----------------------------------------------------------------------------
df_recon = reconcile_trades(conn, tolerance=tolerance)

# Header Section
st.title("Trade Operations Reconciliation Engine")
st.caption(f"Environment: Production | Run Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")

# KPI Cards
total_trades = len(df_recon)
matched_trades = len(df_recon[df_recon['Status'] == 'Match'])
break_trades = total_trades - matched_trades
match_rate = (matched_trades / total_trades * 100) if total_trades > 0 else 0.0
total_exposure = df_recon[df_recon['Status'] != 'Match']['Notional_Diff'].sum()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Trades", f"{total_trades}")
c2.metric("Matched", f"{matched_trades}", delta=f"{match_rate:.1f}%")
c3.metric("Breaks Detected", f"{break_trades}", delta=f"-{break_trades}" if break_trades > 0 else "0", delta_color="inverse")
c4.metric("Match Rate", f"{match_rate:.1f}%")
c5.metric("Total Break Exposure", f"${total_exposure:,.2f}")

st.markdown("---")


# -----------------------------------------------------------------------------
# Main Dashboard Tabs
# -----------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "📋 Reconciliation Blotter",
    "📊 Exception Analytics",
    "🚨 Exception Checklist & SOP",
    "🔍 SQL Analytical Views"
])

# TAB 1: RECONCILIATION BLOTTER
with tab1:
    col_filter1, col_filter2 = st.columns([1, 1])
    with col_filter1:
        status_filter = st.multiselect(
            "Filter by Status",
            options=df_recon['Status'].unique(),
            default=df_recon['Status'].unique()
        )
    with col_filter2:
        broker_filter = st.multiselect(
            "Filter by Broker",
            options=[b for b in df_recon['Broker'].unique() if pd.notna(b)],
            default=[b for b in df_recon['Broker'].unique() if pd.notna(b)]
        )

    filtered_df = df_recon[
        (df_recon['Status'].isin(status_filter)) &
        (df_recon['Broker'].isin(broker_filter))
    ]

    display_cols = [
        'TradeID', 'Date', 'Ticker', 'Side', 'Broker',
        'Internal_Qty', 'Internal_Price', 'Internal_Notional',
        'Broker_Qty', 'Broker_Price', 'Broker_Notional',
        'Qty_Diff', 'Price_Diff', 'Notional_Diff',
        'Status', 'Discrepancy_Details'
    ]

    st.dataframe(
        filtered_df[display_cols].style.format({
            'Internal_Price': '${:,.2f}',
            'Internal_Notional': '${:,.2f}',
            'Broker_Price': '${:,.2f}',
            'Broker_Notional': '${:,.2f}',
            'Price_Diff': '${:+,.2f}',
            'Notional_Diff': '${:,.2f}',
            'Internal_Qty': '{:,.0f}',
            'Broker_Qty': '{:,.0f}',
            'Qty_Diff': '{:+,.0f}'
        }),
        use_container_width=True,
        height=320
    )


# TAB 2: EXCEPTION ANALYTICS
with tab2:
    col_a, col_b = st.columns([1, 1])
    
    with col_a:
        st.subheader("Breaks by Category")
        status_breakdown = df_recon['Status'].value_counts().reset_index()
        status_breakdown.columns = ['Category', 'Count']
        st.bar_chart(data=status_breakdown, x='Category', y='Count')

    with col_b:
        st.subheader("Financial Exposure by Category")
        exp_breakdown = df_recon.groupby('Status')['Notional_Diff'].sum().reset_index()
        exp_breakdown.columns = ['Category', 'Exposure ($)']
        st.dataframe(
            exp_breakdown.style.format({'Exposure ($)': '${:,.2f}'}),
            use_container_width=True
        )


# TAB 3: EXCEPTION CHECKLIST & SOP
with tab3:
    st.subheader("Trade Operations Standard Operating Procedure (SOP) Action Items")
    breaks_df = df_recon[df_recon['Status'] != 'Match'].copy()

    if len(breaks_df) == 0:
        st.success("🎉 All trades fully matched! No active exceptions to investigate.")
    else:
        sop_cols = [
            'TradeID', 'Ticker', 'Broker', 'Status',
            'Notional_Diff', 'SOP_Action', 'SOP_Escalation'
        ]
        st.dataframe(
            breaks_df[sop_cols].rename(columns={'Notional_Diff': 'Exposure ($)'}).style.format({'Exposure ($)': '${:,.2f}'}),
            use_container_width=True
        )


# TAB 4: SQL ANALYTICAL VIEWS
with tab4:
    st.subheader("Live SQL Analytical Views (`trades.db`)")
    st.markdown("Query the pre-compiled views `v_recon_summary` and `v_trade_reconciliation` directly:")

    sql_tab_a, sql_tab_b = st.tabs(["v_recon_summary", "v_trade_reconciliation"])

    with sql_tab_a:
        summary_sql_df = pd.read_sql_query("SELECT * FROM v_recon_summary", conn)
        st.dataframe(summary_sql_df, use_container_width=True)

    with sql_tab_b:
        recon_sql_df = pd.read_sql_query("SELECT * FROM v_trade_reconciliation", conn)
        st.dataframe(recon_sql_df, use_container_width=True)


# -----------------------------------------------------------------------------
# Excel Report Download
# -----------------------------------------------------------------------------
st.markdown("---")
st.subheader("📥 Export Institutional Excel Report")
st.write("Generate the multi-tab formatted Excel workbook containing the Executive Summary, Detailed Blotter, and SOP Checklist.")

excel_buffer = io.BytesIO()
build_excel_report(df_recon, excel_buffer, datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC'))
excel_buffer.seek(0)

st.download_button(
    label="⬇️ Download Reconciliation Report (.xlsx)",
    data=excel_buffer,
    file_name=f"trade_reconciliation_report_{datetime.utcnow().strftime('%Y%m%d')}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    use_container_width=True
)
