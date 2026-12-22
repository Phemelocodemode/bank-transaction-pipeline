"""Save the gold tables as Parquet files for the Power BI report to read."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "powerbi"


def label(col):  # card_testing -> Card testing
    return f"upper({col}[1]) || replace({col}[2:], '_', ' ')"


TABLES = {
    "transactions": f"""select transaction_date, transaction_hour, customer_id, merchant_id, channel, direction, status, province, amount,
                        is_flagged, is_fraud, {label('fraud_type')} as fraud_type from gold.fct_transactions""",
    "alerts": f"""select f.transaction_id, {label('f.rule_name')} as rule_name, t.transaction_date, t.transaction_ts, t.customer_id, t.channel,
                  t.province, t.amount, t.is_fraud from gold.fct_fraud_flags f join gold.fct_transactions t using (transaction_id)""",
    "customers": "select * from gold.dim_customer",
    "merchants": "select * from gold.dim_merchant",
    "dates": "select * from gold.dim_date",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(ROOT / "data" / "bank.duckdb"), read_only=True)
    for name, sql in TABLES.items():
        con.execute(f"copy ({sql}) to '{(OUT / (name + '.parquet')).as_posix()}' (format parquet)")
    print(f"power bi: {len(TABLES)} tables exported")


if __name__ == "__main__":
    main()
