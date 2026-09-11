-- =============================================================================
-- Trade Operations Reconciliation Views & Queries
-- Database: SQLite 3.39+
-- Purpose: Perform automated trade matching and anomaly detection between
--          internal OMS/EMS trade records and external broker execution reports.
-- =============================================================================

-- 1. Create / Refresh Detailed Reconciliation View
DROP VIEW IF EXISTS v_trade_reconciliation;

CREATE VIEW v_trade_reconciliation AS
SELECT
    COALESCE(i.TradeID, b.TradeID) AS TradeID,
    COALESCE(i.Date, b.Date) AS TradeDate,
    COALESCE(i.Ticker, b.Ticker) AS Ticker,
    COALESCE(i.Side, b.Side) AS Side,
    COALESCE(i.Broker, b.Broker) AS Broker,
    
    -- Internal Records
    i.Quantity AS Internal_Qty,
    i.Price AS Internal_Price,
    ROUND(COALESCE(i.Quantity, 0) * COALESCE(i.Price, 0.0), 2) AS Internal_Notional,
    
    -- Broker Records
    b.Quantity AS Broker_Qty,
    b.Price AS Broker_Price,
    ROUND(COALESCE(b.Quantity, 0) * COALESCE(b.Price, 0.0), 2) AS Broker_Notional,
    
    -- Variances
    (COALESCE(i.Quantity, 0) - COALESCE(b.Quantity, 0)) AS Qty_Diff,
    ROUND(COALESCE(i.Price, 0.0) - COALESCE(b.Price, 0.0), 4) AS Price_Diff,
    ROUND(ABS(COALESCE(i.Quantity, 0) * COALESCE(i.Price, 0.0) - COALESCE(b.Quantity, 0) * COALESCE(b.Price, 0.0)), 2) AS Notional_Diff,
    
    -- Reconciliation Status Flag
    CASE
        WHEN i.TradeID IS NULL THEN 'Missing Internally'
        WHEN b.TradeID IS NULL THEN 'Missing at Broker'
        WHEN i.Price != b.Price AND i.Quantity != b.Quantity THEN 'Price & Qty Mismatch'
        WHEN i.Price != b.Price THEN 'Price Mismatch'
        WHEN i.Quantity != b.Quantity THEN 'Quantity Mismatch'
        ELSE 'Match'
    END AS Status,
    
    -- Operational Root Cause & Detail
    CASE
        WHEN i.TradeID IS NULL THEN 'Executed by broker; unbooked in internal OMS (unbooked trade risk)'
        WHEN b.TradeID IS NULL THEN 'Booked internally; missing broker confirmation (execution break)'
        WHEN i.Price != b.Price AND i.Quantity != b.Quantity THEN 'Simultaneous price and quantity mismatch'
        WHEN i.Price != b.Price THEN 'Price variance: Int $' || printf('%.2f', i.Price) || ' vs Brk $' || printf('%.2f', b.Price)
        WHEN i.Quantity != b.Quantity THEN 'Quantity variance: Int ' || i.Quantity || ' vs Brk ' || b.Quantity
        ELSE 'Reconciled'
    END AS Discrepancy_Reason

FROM internal_trades i
FULL OUTER JOIN broker_trades b ON i.TradeID = b.TradeID;


-- 2. Create / Refresh Executive Summary View
DROP VIEW IF EXISTS v_recon_summary;

CREATE VIEW v_recon_summary AS
SELECT
    COUNT(*) AS Total_Unique_Trades,
    SUM(CASE WHEN Status = 'Match' THEN 1 ELSE 0 END) AS Matched_Count,
    SUM(CASE WHEN Status = 'Price Mismatch' THEN 1 ELSE 0 END) AS Price_Mismatch_Count,
    SUM(CASE WHEN Status = 'Quantity Mismatch' THEN 1 ELSE 0 END) AS Qty_Mismatch_Count,
    SUM(CASE WHEN Status = 'Price & Qty Mismatch' THEN 1 ELSE 0 END) AS Price_Qty_Mismatch_Count,
    SUM(CASE WHEN Status = 'Missing at Broker' THEN 1 ELSE 0 END) AS Missing_Broker_Count,
    SUM(CASE WHEN Status = 'Missing Internally' THEN 1 ELSE 0 END) AS Missing_Internal_Count,
    SUM(CASE WHEN Status != 'Match' THEN 1 ELSE 0 END) AS Total_Breaks_Count,
    ROUND(100.0 * SUM(CASE WHEN Status = 'Match' THEN 1 ELSE 0 END) / COUNT(*), 2) AS Match_Rate_Pct,
    ROUND(SUM(Internal_Notional), 2) AS Total_Internal_Notional,
    ROUND(SUM(Broker_Notional), 2) AS Total_Broker_Notional,
    ROUND(SUM(CASE WHEN Status != 'Match' THEN Notional_Diff ELSE 0 END), 2) AS Total_Break_Notional_Diff
FROM v_trade_reconciliation;


-- =============================================================================
-- Operational Query Templates for Analysts
-- =============================================================================

-- Query A: Filter all active breaks requiring investigation
-- SELECT TradeID, TradeDate, Ticker, Broker, Status, Discrepancy_Reason, Notional_Diff
-- FROM v_trade_reconciliation
-- WHERE Status != 'Match'
-- ORDER BY Notional_Diff DESC;

-- Query B: Filter breaks by broker to prepare broker query email
-- SELECT TradeID, Ticker, Side, Broker, Status, Discrepancy_Reason, Notional_Diff
-- FROM v_trade_reconciliation
-- WHERE Broker = 'Morgan Stanley' AND Status != 'Match';

-- Query C: Identify high-risk unbooked broker trades (Missing Internally)
-- SELECT TradeID, TradeDate, Ticker, Broker_Qty, Broker_Price, Broker_Notional, Broker
-- FROM v_trade_reconciliation
-- WHERE Status = 'Missing Internally';
