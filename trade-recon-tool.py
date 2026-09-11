import os
import sys
import argparse
import sqlite3
import logging
from datetime import datetime
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Ensure UTF-8 stdout for Windows consoles
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# -----------------------------------------------------------------------------
# Logging Configuration
# -----------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)

log_file_path = os.path.join(LOG_DIR, 'recon_audit.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(log_file_path, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("TradeRecon")


# -----------------------------------------------------------------------------
# Reconciliation Core Logic
# -----------------------------------------------------------------------------
def reconcile_trades(conn: sqlite3.Connection, tolerance: float = 0.0) -> pd.DataFrame:
    """
    Extracts trade data from internal and broker tables, performs outer join on TradeID,
    and applies reconciliation rules with tolerance and operational break classification.
    """
    logger.info("Querying internal and broker trade tables...")
    internal_df = pd.read_sql_query("SELECT * FROM internal_trades", conn)
    broker_df = pd.read_sql_query("SELECT * FROM broker_trades", conn)

    logger.info(f"Loaded {len(internal_df)} internal records and {len(broker_df)} broker records.")

    # Outer merge on TradeID
    merged = pd.merge(
        internal_df,
        broker_df,
        on='TradeID',
        how='outer',
        suffixes=('_internal', '_broker')
    )

    # Reconciled fields
    reconciled_rows = []
    for _, row in merged.iterrows():
        trade_id = row['TradeID']
        has_internal = pd.notna(row['Ticker_internal'])
        has_broker = pd.notna(row['Ticker_broker'])

        ticker = row['Ticker_internal'] if has_internal else row['Ticker_broker']
        trade_date = row['Date_internal'] if has_internal else row['Date_broker']
        side = row['Side_internal'] if has_internal else row['Side_broker']
        broker = row['Broker_broker'] if has_broker else row['Broker_internal']

        qty_int = float(row['Quantity_internal']) if has_internal and pd.notna(row['Quantity_internal']) else 0.0
        price_int = float(row['Price_internal']) if has_internal and pd.notna(row['Price_internal']) else 0.0
        notional_int = round(qty_int * price_int, 2)

        qty_brk = float(row['Quantity_broker']) if has_broker and pd.notna(row['Quantity_broker']) else 0.0
        price_brk = float(row['Price_broker']) if has_broker and pd.notna(row['Price_broker']) else 0.0
        notional_brk = round(qty_brk * price_brk, 2)

        qty_diff = qty_int - qty_brk
        price_diff = round(price_int - price_brk, 4)
        notional_diff = round(abs(notional_int - notional_brk), 2)

        # Status & Root-cause classification
        if not has_internal:
            status = 'Missing Internally'
            details = f"Unbooked trade from {broker}: {qty_brk:.0f} shs @ ${price_brk:.2f} (${notional_brk:,.2f})"
            sop_action = f"URGENT: Verify execution with Front Office desk immediately; book manual trade ticket in OMS."
            sop_escalation = "Front Office Desk / Trade Support"
        elif not has_broker:
            status = 'Missing at Broker'
            details = f"Internal order booked but unconfirmed by {broker}: {qty_int:.0f} shs @ ${price_int:.2f}"
            sop_action = f"Check OMS FIX drop-copy feed. Contact {broker} trade operations to verify if order was filled or cancelled."
            sop_escalation = "Broker Trade Operations"
        else:
            price_match = abs(price_diff) <= tolerance
            qty_match = (qty_int == qty_brk)

            if price_match and qty_match:
                status = 'Match'
                details = 'Fully matched within acceptable tolerance'
                sop_action = 'None (Fully Reconciled)'
                sop_escalation = 'None'
            elif not price_match and not qty_match:
                status = 'Price & Qty Mismatch'
                details = f"Price diff: ${price_diff:+.2f} | Qty diff: {qty_diff:+.0f}"
                sop_action = f"Review execution ticket. Contact {broker} to resolve simultaneous price/quantity discrepancy."
                sop_escalation = "Desk Head / Broker Ops"
            elif not price_match:
                status = 'Price Mismatch'
                details = f"Internal ${price_int:.2f} vs Broker ${price_brk:.2f} (Diff: ${price_diff:+.2f})"
                sop_action = f"Verify limit order price on trader blotter; request price amend / trade bust from {broker} if broker booked incorrectly."
                sop_escalation = "Broker Trade Support"
            else:
                status = 'Quantity Mismatch'
                details = f"Internal {qty_int:.0f} vs Broker {qty_brk:.0f} (Diff: {qty_diff:+.0f})"
                sop_action = f"Check for partial fills or block trade allocation mismatch with {broker} operations."
                sop_escalation = "Middle Office / Clearing"

        reconciled_rows.append({
            'TradeID': trade_id,
            'Date': trade_date,
            'Ticker': ticker,
            'Side': side,
            'Broker': broker,
            'Internal_Qty': qty_int if has_internal else None,
            'Internal_Price': price_int if has_internal else None,
            'Internal_Notional': notional_int if has_internal else None,
            'Broker_Qty': qty_brk if has_broker else None,
            'Broker_Price': price_brk if has_broker else None,
            'Broker_Notional': notional_brk if has_broker else None,
            'Qty_Diff': qty_diff,
            'Price_Diff': price_diff,
            'Notional_Diff': notional_diff,
            'Status': status,
            'Discrepancy_Details': details,
            'SOP_Action': sop_action,
            'SOP_Escalation': sop_escalation
        })

    return pd.DataFrame(reconciled_rows)


# -----------------------------------------------------------------------------
# Excel Report Builder (Institutional Multi-Tab Format)
# -----------------------------------------------------------------------------
def build_excel_report(df: pd.DataFrame, output_path: str, run_timestamp: str):
    logger.info(f"Generating institutional Excel workbook at {output_path}...")
    wb = Workbook()

    # Style constants
    FONT_TITLE = Font(name="Calibri", size=16, bold=True, color="1F4E79")
    FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="595959")
    FONT_HEADER = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    FONT_CARD_TITLE = Font(name="Calibri", size=9, bold=True, color="595959")
    FONT_CARD_VALUE = Font(name="Calibri", size=18, bold=True, color="1F4E79")
    FONT_BOLD = Font(name="Calibri", size=11, bold=True)
    FONT_REGULAR = Font(name="Calibri", size=10)

    FILL_HEADER_PRIMARY = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    FILL_HEADER_SECONDARY = PatternFill(start_color="2F5597", end_color="2F5597", fill_type="solid")
    FILL_CARD_BG = PatternFill(start_color="F2F4F8", end_color="F2F4F8", fill_type="solid")
    FILL_ZEBRA = PatternFill(start_color="F9FAFB", end_color="F9FAFB", fill_type="solid")

    FILL_STATUS_MATCH = PatternFill(start_color="D4EDDA", end_color="D4EDDA", fill_type="solid")      # Soft Green
    FILL_STATUS_MISMATCH = PatternFill(start_color="F8D7DA", end_color="F8D7DA", fill_type="solid")   # Soft Red
    FILL_STATUS_MISSING = PatternFill(start_color="FFF3CD", end_color="FFF3CD", fill_type="solid")    # Soft Amber

    FONT_STATUS_MATCH = Font(name="Calibri", size=10, bold=True, color="155724")
    FONT_STATUS_MISMATCH = Font(name="Calibri", size=10, bold=True, color="721C24")
    FONT_STATUS_MISSING = Font(name="Calibri", size=10, bold=True, color="856404")

    THIN_BORDER = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )
    CARD_BORDER = Border(
        left=Side(style='medium', color='1F4E79'),
        right=Side(style='thin', color='B0C4DE'),
        top=Side(style='thin', color='B0C4DE'),
        bottom=Side(style='thin', color='B0C4DE')
    )

    # -------------------------------------------------------------------------
    # TAB 1: EXECUTIVE SUMMARY
    # -------------------------------------------------------------------------
    ws_summary = wb.active
    ws_summary.title = "Executive Summary"
    ws_summary.views.sheetView[0].showGridLines = True

    # Title & Metadata
    ws_summary["A1"] = "DAILY TRADE RECONCILIATION DASHBOARD"
    ws_summary["A1"].font = FONT_TITLE
    ws_summary["A2"] = f"Trade Operations | Run Timestamp: {run_timestamp} | Environment: Production"
    ws_summary["A2"].font = FONT_SUBTITLE

    # Summary Metrics
    total_trades = len(df)
    matched_trades = len(df[df['Status'] == 'Match'])
    break_trades = total_trades - matched_trades
    match_rate = (matched_trades / total_trades * 100) if total_trades > 0 else 0.0
    total_break_notional = df[df['Status'] != 'Match']['Notional_Diff'].sum()

    # KPI Metric Cards (Row 4 to 6)
    kpis = [
        ("TOTAL TRADES", f"{total_trades}", "A", "B"),
        ("MATCHED TRADES", f"{matched_trades}", "C", "D"),
        ("TOTAL BREAKS", f"{break_trades}", "E", "F"),
        ("MATCH RATE", f"{match_rate:.1f}%", "G", "H"),
        ("TOTAL BREAK NOTIONAL", f"${total_break_notional:,.2f}", "I", "J")
    ]

    for title, val, c_start, c_end in kpis:
        # Title cell
        cell_t = f"{c_start}4"
        cell_v = f"{c_start}5"
        ws_summary.merge_cells(f"{c_start}4:{c_end}4")
        ws_summary.merge_cells(f"{c_start}5:{c_end}5")
        
        ws_summary[cell_t] = title
        ws_summary[cell_t].font = FONT_CARD_TITLE
        ws_summary[cell_t].alignment = Alignment(horizontal="center", vertical="center")
        
        ws_summary[cell_v] = val
        ws_summary[cell_v].font = FONT_CARD_VALUE
        ws_summary[cell_v].alignment = Alignment(horizontal="center", vertical="center")

        for row_idx in range(4, 6):
            for col_letter in [c_start, c_end]:
                cell = ws_summary[f"{col_letter}{row_idx}"]
                cell.fill = FILL_CARD_BG
                cell.border = CARD_BORDER

    # Status Breakdown Table (Row 8 onwards)
    ws_summary["A8"] = "RECONCILIATION BREAKDOWN BY CATEGORY"
    ws_summary["A8"].font = FONT_BOLD

    headers_breakdown = ["Category", "Count", "% of Total", "Break Notional Impact ($)", "Severity / Risk Level"]
    for col_idx, h in enumerate(headers_breakdown, start=1):
        cell = ws_summary.cell(row=9, column=col_idx, value=h)
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER_PRIMARY
        cell.alignment = Alignment(horizontal="center", vertical="center")

    status_counts = df.groupby('Status').agg(
        Count=('TradeID', 'count'),
        Break_Notional=('Notional_Diff', 'sum')
    ).reset_index()

    severity_map = {
        'Match': 'Resolved',
        'Price Mismatch': 'Medium (PnL Impact)',
        'Quantity Mismatch': 'High (Position Over/Underfill)',
        'Price & Qty Mismatch': 'High (Execution Discrepancy)',
        'Missing at Broker': 'High (Execution Break)',
        'Missing Internally': 'CRITICAL (Unbooked Trade Risk)'
    }

    current_row = 10
    for _, row in status_counts.iterrows():
        pct = (row['Count'] / total_trades * 100) if total_trades > 0 else 0
        cat = row['Status']
        ws_summary.cell(row=current_row, column=1, value=cat).font = FONT_BOLD
        ws_summary.cell(row=current_row, column=2, value=int(row['Count'])).alignment = Alignment(horizontal="right")
        
        pct_cell = ws_summary.cell(row=current_row, column=3, value=pct / 100.0)
        pct_cell.number_format = '0.0%'
        pct_cell.alignment = Alignment(horizontal="right")

        notional_cell = ws_summary.cell(row=current_row, column=4, value=float(row['Break_Notional']))
        notional_cell.number_format = '$#,##0.00'
        notional_cell.alignment = Alignment(horizontal="right")

        sev_cell = ws_summary.cell(row=current_row, column=5, value=severity_map.get(cat, 'Medium'))
        sev_cell.alignment = Alignment(horizontal="center")

        for col_idx in range(1, 6):
            cell = ws_summary.cell(row=current_row, column=col_idx)
            cell.border = THIN_BORDER
            if cat == 'Match':
                cell.fill = FILL_STATUS_MATCH
            elif 'Missing' in cat:
                cell.fill = FILL_STATUS_MISSING
            else:
                cell.fill = FILL_STATUS_MISMATCH

        current_row += 1

    # Operations Sign-Off Box (Row 18 onwards)
    sign_row = current_row + 3
    ws_summary.cell(row=sign_row, column=1, value="OPERATIONAL SIGN-OFF & CONTROLS").font = FONT_BOLD
    ws_summary.cell(row=sign_row + 1, column=1, value="Prepared By (Analyst):").font = FONT_REGULAR
    ws_summary.cell(row=sign_row + 1, column=2, value="Trade Operations Analyst")
    ws_summary.cell(row=sign_row + 2, column=1, value="Reviewed By (Supervisor):").font = FONT_REGULAR
    ws_summary.cell(row=sign_row + 2, column=2, value="Pending EOD Desk Sign-off")
    ws_summary.cell(row=sign_row + 3, column=1, value="EOD Sign-Off Status:").font = FONT_REGULAR
    ws_summary.cell(row=sign_row + 3, column=2, value="PENDING BREAK RESOLUTION" if break_trades > 0 else "APPROVED")

    for r in range(sign_row + 1, sign_row + 4):
        for c in range(1, 4):
            ws_summary.cell(row=r, column=c).border = THIN_BORDER

    # -------------------------------------------------------------------------
    # TAB 2: RECONCILIATION DETAILS
    # -------------------------------------------------------------------------
    ws_details = wb.create_sheet(title="Recon Details")
    ws_details.views.sheetView[0].showGridLines = True

    headers_details = [
        "Trade ID", "Trade Date", "Ticker", "Side", "Broker",
        "Int Qty", "Int Price", "Int Notional",
        "Brk Qty", "Brk Price", "Brk Notional",
        "Qty Diff", "Price Diff", "Notional Diff ($)",
        "Recon Status", "Discrepancy Details"
    ]

    for col_idx, h in enumerate(headers_details, start=1):
        cell = ws_details.cell(row=1, column=col_idx, value=h)
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER_PRIMARY
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for row_idx, row in df.iterrows():
        r = row_idx + 2
        status = row['Status']

        ws_details.cell(row=r, column=1, value=row['TradeID']).alignment = Alignment(horizontal="center")
        ws_details.cell(row=r, column=2, value=str(row['Date']) if pd.notna(row['Date']) else "-").alignment = Alignment(horizontal="center")
        ws_details.cell(row=r, column=3, value=str(row['Ticker']) if pd.notna(row['Ticker']) else "-").alignment = Alignment(horizontal="center")
        ws_details.cell(row=r, column=4, value=str(row['Side']) if pd.notna(row['Side']) else "-").alignment = Alignment(horizontal="center")
        ws_details.cell(row=r, column=5, value=str(row['Broker']) if pd.notna(row['Broker']) else "-").alignment = Alignment(horizontal="left")

        # Int Qty, Price, Notional
        c_iqty = ws_details.cell(row=r, column=6, value=row['Internal_Qty'] if pd.notna(row['Internal_Qty']) else None)
        c_iqty.number_format = '#,##0'
        c_iprice = ws_details.cell(row=r, column=7, value=row['Internal_Price'] if pd.notna(row['Internal_Price']) else None)
        c_iprice.number_format = '$#,##0.00'
        c_inot = ws_details.cell(row=r, column=8, value=row['Internal_Notional'] if pd.notna(row['Internal_Notional']) else None)
        c_inot.number_format = '$#,##0.00'

        # Brk Qty, Price, Notional
        c_bqty = ws_details.cell(row=r, column=9, value=row['Broker_Qty'] if pd.notna(row['Broker_Qty']) else None)
        c_bqty.number_format = '#,##0'
        c_bprice = ws_details.cell(row=r, column=10, value=row['Broker_Price'] if pd.notna(row['Broker_Price']) else None)
        c_bprice.number_format = '$#,##0.00'
        c_bnot = ws_details.cell(row=r, column=11, value=row['Broker_Notional'] if pd.notna(row['Broker_Notional']) else None)
        c_bnot.number_format = '$#,##0.00'

        # Diffs
        c_qdiff = ws_details.cell(row=r, column=12, value=row['Qty_Diff'])
        c_qdiff.number_format = '+#,##0;-#,##0;0'
        c_pdiff = ws_details.cell(row=r, column=13, value=row['Price_Diff'])
        c_pdiff.number_format = '+$#,##0.00;-$#,##0.00;$0.00'
        c_ndiff = ws_details.cell(row=r, column=14, value=row['Notional_Diff'])
        c_ndiff.number_format = '$#,##0.00'

        # Status & Details
        c_status = ws_details.cell(row=r, column=15, value=status)
        c_status.alignment = Alignment(horizontal="center")
        c_desc = ws_details.cell(row=r, column=16, value=row['Discrepancy_Details'])
        c_desc.alignment = Alignment(horizontal="left")

        # Highlight entire row or status pill
        for col_idx in range(1, len(headers_details) + 1):
            cell = ws_details.cell(row=r, column=col_idx)
            cell.border = THIN_BORDER
            if col_idx == 15:  # Status column highlight
                if status == 'Match':
                    cell.fill = FILL_STATUS_MATCH
                    cell.font = FONT_STATUS_MATCH
                elif 'Missing' in status:
                    cell.fill = FILL_STATUS_MISSING
                    cell.font = FONT_STATUS_MISSING
                else:
                    cell.fill = FILL_STATUS_MISMATCH
                    cell.font = FONT_STATUS_MISMATCH
            elif row_idx % 2 == 1:
                cell.fill = FILL_ZEBRA

    ws_details.freeze_panes = "A2"
    ws_details.auto_filter.ref = f"A1:{get_column_letter(len(headers_details))}{len(df) + 1}"

    # -------------------------------------------------------------------------
    # TAB 3: EXCEPTION CHECKLIST & SOP
    # -------------------------------------------------------------------------
    ws_sop = wb.create_sheet(title="Exception Checklist & SOP")
    ws_sop.views.sheetView[0].showGridLines = True

    headers_sop = [
        "Item #", "Trade ID", "Ticker", "Counterparty Broker",
        "Break Category", "Exposure ($)", "SOP Investigation Action",
        "Escalation Target", "Analyst Assigned", "Resolution Status", "Notes / Ticket Ref"
    ]

    for col_idx, h in enumerate(headers_sop, start=1):
        cell = ws_sop.cell(row=1, column=col_idx, value=h)
        cell.font = FONT_HEADER
        cell.fill = FILL_HEADER_SECONDARY
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    breaks_df = df[df['Status'] != 'Match'].copy()
    for idx, (_, row) in enumerate(breaks_df.iterrows(), start=1):
        r = idx + 1
        ws_sop.cell(row=r, column=1, value=f"EX-{idx:03d}").alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=2, value=row['TradeID']).alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=3, value=row['Ticker']).alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=4, value=row['Broker']).alignment = Alignment(horizontal="left")
        
        c_cat = ws_sop.cell(row=r, column=5, value=row['Status'])
        c_cat.alignment = Alignment(horizontal="center")
        if 'Missing' in row['Status']:
            c_cat.fill = FILL_STATUS_MISSING
            c_cat.font = FONT_STATUS_MISSING
        else:
            c_cat.fill = FILL_STATUS_MISMATCH
            c_cat.font = FONT_STATUS_MISMATCH

        c_exp = ws_sop.cell(row=r, column=6, value=row['Notional_Diff'])
        c_exp.number_format = '$#,##0.00'
        c_exp.alignment = Alignment(horizontal="right")

        ws_sop.cell(row=r, column=7, value=row['SOP_Action']).alignment = Alignment(horizontal="left")
        ws_sop.cell(row=r, column=8, value=row['SOP_Escalation']).alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=9, value="Trade Ops Analyst").alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=10, value="Open - Investigating").alignment = Alignment(horizontal="center")
        ws_sop.cell(row=r, column=11, value="").alignment = Alignment(horizontal="left")

        for col_idx in range(1, len(headers_sop) + 1):
            ws_sop.cell(row=r, column=col_idx).border = THIN_BORDER

    ws_sop.freeze_panes = "A2"
    ws_sop.auto_filter.ref = f"A1:{get_column_letter(len(headers_sop))}{len(breaks_df) + 1}"

    # Auto-adjust column widths across all sheets
    for ws in [ws_summary, ws_details, ws_sop]:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or '')
                if cell.number_format and '$' in cell.number_format:
                    val_str = "$123,456.78"
                max_len = max(max_len, len(val_str))
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # Save workbook
    wb.save(output_path)
    logger.info(f"✅ Multi-tab Excel reconciliation report saved to: {output_path}")


# -----------------------------------------------------------------------------
# Main CLI Controller
# -----------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Institutional Trade Reconciliation Tool (Operations Standard)")
    parser.add_argument('--db', default=os.path.join(BASE_DIR, 'trades.db'), help="Path to SQLite trades.db")
    parser.add_argument('--output', default=os.path.join(BASE_DIR, 'reconciliation_report.xlsx'), help="Excel output path")
    parser.add_argument('--tolerance', type=float, default=0.0, help="Allowable price variance tolerance (default 0.0)")
    parser.add_argument('--summary-only', action='store_true', help="Print summary statistics to stdout without overwriting Excel")

    args = parser.parse_args()

    logger.info("=" * 70)
    logger.info("STARTING END-OF-DAY (EOD) TRADE RECONCILIATION RUN")
    logger.info(f"Database: {args.db} | Tolerance: ${args.tolerance:.4f}")
    logger.info("=" * 70)

    if not os.path.exists(args.db):
        logger.error(f"Database not found at {args.db}. Please execute 'scripts/load_to_db.py' first.")
        sys.exit(1)

    conn = sqlite3.connect(args.db)
    try:
        recon_df = reconcile_trades(conn, tolerance=args.tolerance)

        run_time_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

        # Operational Statistics
        total = len(recon_df)
        matches = len(recon_df[recon_df['Status'] == 'Match'])
        breaks = total - matches
        break_exposure = recon_df[recon_df['Status'] != 'Match']['Notional_Diff'].sum()
        match_rate = (matches / total * 100) if total > 0 else 0

        logger.info("-" * 70)
        logger.info(f"RUN METRICS: Total={total} | Matched={matches} ({match_rate:.1f}%) | Breaks={breaks} | Exposure=${break_exposure:,.2f}")
        logger.info("-" * 70)

        for _, b in recon_df[recon_df['Status'] != 'Match'].iterrows():
            logger.warning(f"  [BREAK] TradeID={b['TradeID']} ({b['Ticker']}) | {b['Status']} | Broker={b['Broker']} | Notional=${b['Notional_Diff']:,.2f} | {b['Discrepancy_Details']}")

        if not args.summary_only:
            build_excel_report(recon_df, args.output, run_time_str)

        logger.info("=" * 70)
        logger.info("TRADE RECONCILIATION RUN FINISHED SUCCESSFULLY")
        logger.info("=" * 70)

    finally:
        conn.close()


if __name__ == '__main__':
    main()
