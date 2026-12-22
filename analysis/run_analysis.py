"""Run every question in questions.sql and save the answers to results.md."""
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent


def main():
    con = duckdb.connect(str(HERE.parent / "data" / "bank.duckdb"), read_only=True)
    out = ["# Query results", "", "Made by `analysis/run_analysis.py` from `questions.sql`. Synthetic data."]
    for block in (HERE / "questions.sql").read_text(encoding="utf-8").split("-- Q")[1:]:
        title, sql = block.split("\n", 1)
        res = con.execute(sql.strip().rstrip(";"))
        cols = [d[0] for d in res.description]
        out += ["", f"## Q{title.strip()}", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        out += ["| " + " | ".join(f"{v:,}" if not isinstance(v, str) and v is not None else str(v) for v in r) + " |" for r in res.fetchall()]
    (HERE / "results.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("analysis: wrote analysis/results.md")


if __name__ == "__main__":
    main()
