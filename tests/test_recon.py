import os
import sys
import sqlite3
import unittest
import pandas as pd

# Add root directory to sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# Import module
import importlib
recon_module = importlib.import_module("trade-recon-tool")
reconcile_trades = recon_module.reconcile_trades


class TestTradeReconciliation(unittest.TestCase):
    def setUp(self):
        """Set up an in-memory SQLite database for testing."""
        self.conn = sqlite3.connect(":memory:")
        self.cursor = self.conn.cursor()

        # Create schemas
        self.cursor.execute("""
            CREATE TABLE internal_trades (
                TradeID INTEGER,
                Date TEXT,
                Ticker TEXT,
                Quantity REAL,
                Price REAL,
                Side TEXT,
                Broker TEXT
            );
        """)
        self.cursor.execute("""
            CREATE TABLE broker_trades (
                TradeID INTEGER,
                Date TEXT,
                Ticker TEXT,
                Quantity REAL,
                Price REAL,
                Side TEXT,
                Broker TEXT
            );
        """)

    def tearDown(self):
        self.conn.close()

    def test_perfect_match(self):
        """Verify that identical records produce a 'Match' status with 0 notional diff."""
        self.cursor.execute("INSERT INTO internal_trades VALUES (1, '2025-07-18', 'AAPL', 100, 150.0, 'Buy', 'MS')")
        self.cursor.execute("INSERT INTO broker_trades VALUES (1, '2025-07-18', 'AAPL', 100, 150.0, 'Buy', 'MS')")
        self.conn.commit()

        df = reconcile_trades(self.conn)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Status'], 'Match')
        self.assertEqual(df.iloc[0]['Notional_Diff'], 0.0)

    def test_price_mismatch(self):
        """Verify that price difference triggers 'Price Mismatch'."""
        self.cursor.execute("INSERT INTO internal_trades VALUES (2, '2025-07-18', 'MSFT', 50, 300.0, 'Buy', 'GS')")
        self.cursor.execute("INSERT INTO broker_trades VALUES (2, '2025-07-18', 'MSFT', 50, 295.0, 'Buy', 'GS')")
        self.conn.commit()

        df = reconcile_trades(self.conn)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Status'], 'Price Mismatch')
        self.assertEqual(df.iloc[0]['Price_Diff'], 5.0)
        self.assertEqual(df.iloc[0]['Notional_Diff'], 250.0)

    def test_quantity_mismatch(self):
        """Verify that quantity discrepancy triggers 'Quantity Mismatch'."""
        self.cursor.execute("INSERT INTO internal_trades VALUES (3, '2025-07-18', 'NVDA', 40, 500.0, 'Buy', 'MS')")
        self.cursor.execute("INSERT INTO broker_trades VALUES (3, '2025-07-18', 'NVDA', 35, 500.0, 'Buy', 'MS')")
        self.conn.commit()

        df = reconcile_trades(self.conn)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Status'], 'Quantity Mismatch')
        self.assertEqual(df.iloc[0]['Qty_Diff'], 5.0)
        self.assertEqual(df.iloc[0]['Notional_Diff'], 2500.0)

    def test_missing_at_broker(self):
        """Verify unconfirmed internal order is flagged as 'Missing at Broker'."""
        self.cursor.execute("INSERT INTO internal_trades VALUES (4, '2025-07-18', 'AMZN', 10, 1000.0, 'Sell', 'HSBC')")
        self.conn.commit()

        df = reconcile_trades(self.conn)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Status'], 'Missing at Broker')
        self.assertEqual(df.iloc[0]['Notional_Diff'], 10000.0)

    def test_missing_internally(self):
        """Verify unbooked broker execution is flagged as 'Missing Internally'."""
        self.cursor.execute("INSERT INTO broker_trades VALUES (5, '2025-07-18', 'META', 20, 200.0, 'Sell', 'Barclays')")
        self.conn.commit()

        df = reconcile_trades(self.conn)
        self.assertEqual(len(df), 1)
        self.assertEqual(df.iloc[0]['Status'], 'Missing Internally')
        self.assertEqual(df.iloc[0]['Notional_Diff'], 4000.0)

    def test_tolerance_matching(self):
        """Verify tolerance handles minor cent/fee rounding differences."""
        self.cursor.execute("INSERT INTO internal_trades VALUES (6, '2025-07-18', 'GOOG', 10, 100.005, 'Buy', 'JPM')")
        self.cursor.execute("INSERT INTO broker_trades VALUES (6, '2025-07-18', 'GOOG', 10, 100.000, 'Buy', 'JPM')")
        self.conn.commit()

        # Without tolerance -> Mismatch
        df_no_tol = reconcile_trades(self.conn, tolerance=0.0)
        self.assertEqual(df_no_tol.iloc[0]['Status'], 'Price Mismatch')

        # With 0.01 tolerance -> Match
        df_tol = reconcile_trades(self.conn, tolerance=0.01)
        self.assertEqual(df_tol.iloc[0]['Status'], 'Match')


class TestSQLReconciliationViews(unittest.TestCase):
    def test_views_execution(self):
        """Verify SQL views compile and produce expected aggregations on trades.db."""
        db_path = os.path.join(BASE_DIR, 'trades.db')
        if not os.path.exists(db_path):
            self.skipTest("trades.db not found; run scripts/load_to_db.py first.")

        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()

        # Verify views exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='view' AND name IN ('v_trade_reconciliation', 'v_recon_summary');")
        views = [row[0] for row in cursor.fetchall()]
        self.assertIn('v_trade_reconciliation', views)
        self.assertIn('v_recon_summary', views)

        # Check summary totals
        summary_row = cursor.execute("SELECT Total_Unique_Trades, Matched_Count, Total_Breaks_Count FROM v_recon_summary").fetchone()
        self.assertEqual(summary_row[0], 7)
        self.assertEqual(summary_row[1], 3)
        self.assertEqual(summary_row[2], 4)

        conn.close()


if __name__ == '__main__':
    unittest.main()
