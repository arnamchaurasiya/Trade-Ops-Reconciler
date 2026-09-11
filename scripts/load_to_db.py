import os
import sys
import sqlite3
import logging
import pandas as pd

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("LoadToDB")

REQUIRED_COLUMNS = {'TradeID', 'Date', 'Ticker', 'Quantity', 'Price', 'Side', 'Broker'}

def validate_dataframe(df: pd.DataFrame, source_name: str) -> None:
    missing_cols = REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(f"[{source_name}] Missing mandatory columns: {missing_cols}")
    if df['TradeID'].isnull().any():
        raise ValueError(f"[{source_name}] Contains null TradeIDs, which violates reconciliation constraints.")
    logger.info(f"Verified schema for {source_name}: {len(df)} records valid.")

def load_data():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, 'data')
    db_path = os.path.join(base_dir, 'trades.db')
    sql_script_path = os.path.join(base_dir, 'scripts', 'reconcile_trades.sql')

    internal_csv = os.path.join(data_dir, 'internal_trades.csv')
    broker_csv = os.path.join(data_dir, 'broker_trades.csv')

    if not os.path.exists(internal_csv) or not os.path.exists(broker_csv):
        logger.error(f"Trade data files missing in {data_dir}. Ensure both internal_trades.csv and broker_trades.csv exist.")
        sys.exit(1)

    logger.info("Ingesting raw trade execution feeds...")
    internal_df = pd.read_csv(internal_csv)
    broker_df = pd.read_csv(broker_csv)

    validate_dataframe(internal_df, "Internal Trades")
    validate_dataframe(broker_df, "Broker Trades")

    logger.info(f"Connecting to database: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    try:
        # Load tables
        internal_df.to_sql('internal_trades', conn, if_exists='replace', index=False)
        broker_df.to_sql('broker_trades', conn, if_exists='replace', index=False)
        logger.info(f"Loaded {len(internal_df)} internal trades and {len(broker_df)} broker trades into SQLite.")

        # Create indexes for high-performance joins
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_internal_tradeid ON internal_trades(TradeID);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broker_tradeid ON broker_trades(TradeID);")
        logger.info("Created database indexes on TradeID.")

        # Execute reconciliation SQL script to initialize/update views
        if os.path.exists(sql_script_path):
            with open(sql_script_path, 'r', encoding='utf-8') as f:
                sql_script = f.read()
            cursor.executescript(sql_script)
            logger.info("Initialized SQL reconciliation views (v_trade_reconciliation, v_recon_summary).")

        conn.commit()
        logger.info("✅ Database ingestion & view compilation completed successfully.")
    except Exception as e:
        logger.error(f"Failed to load data into database: {e}", exc_info=True)
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == '__main__':
    load_data()
