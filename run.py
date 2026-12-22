"""Run the whole pipeline: python run.py   (add --new-data to regenerate the raw files first)"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DBT = "from dbt.cli.main import cli; cli()"


def step(args, cwd=ROOT):
    subprocess.run([sys.executable, *args], cwd=cwd, check=True)


if __name__ == "__main__":
    if "--new-data" in sys.argv or not (ROOT / "data" / "raw").exists():
        step(["pipeline/generate.py"])
        (ROOT / "data" / "bank.duckdb").unlink(missing_ok=True)  # the old bronze rows belong to the old files
    step(["pipeline/ingest.py"])
    step(["-c", DBT, "build", "--profiles-dir", ".", "--quiet"], cwd=ROOT / "dbt")
    step(["analysis/run_analysis.py"])
    step(["pipeline/export_powerbi.py"])
