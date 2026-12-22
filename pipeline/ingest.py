"""Bronze: load the raw files into DuckDB exactly as they arrived (all text), once per file."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


def main():
    con = duckdb.connect(str(ROOT / "data" / "bank.duckdb"))
    con.execute("create schema if not exists bronze")
    con.execute("""create table if not exists bronze.transactions (
        transaction_id varchar, account_id varchar, transaction_ts varchar, channel varchar, direction varchar,
        amount varchar, merchant_id varchar, beneficiary_id varchar, province varchar, status varchar,
        source_file varchar, loaded_at timestamp)""")
    done = {r[0] for r in con.execute("select distinct source_file from bronze.transactions").fetchall()}
    new = [f for f in sorted((RAW / "transactions").glob("*.csv")) if f.name not in done]
    if new:  # one transaction, so a crash can't leave half a load behind
        con.execute("begin")
        con.execute("""insert into bronze.transactions
            select * exclude (filename), parse_filename(filename), now()::timestamp
            from read_csv(?, header = true, all_varchar = true, filename = true)""", [[f.as_posix() for f in new]])
        con.execute("commit")
    for name in ("customers", "accounts", "merchants", "fraud_reports"):
        con.execute(f"create or replace table bronze.{name} as select * from read_csv(?, header = true, all_varchar = true)",
                    [(RAW / f"{name}.csv").as_posix()])
    con.execute("create or replace table bronze.manifest as select * from read_json_auto(?)", [(RAW / "manifest.json").as_posix()])
    total = con.execute("select count(*) from bronze.transactions").fetchone()[0]
    print(f"bronze: {len(new)} new files loaded, {len(done)} already there, {total:,} rows in total")


if __name__ == "__main__":
    main()
