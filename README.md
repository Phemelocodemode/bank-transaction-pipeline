# Bank transaction pipeline with fraud flags

[![tests](https://github.com/Phemelocodemode/bank-transaction-pipeline/actions/workflows/tests.yml/badge.svg)](https://github.com/Phemelocodemode/bank-transaction-pipeline/actions/workflows/tests.yml)

A data pipeline for a made-up South African bank. It takes six months of messy daily transaction files
(about 720,000 rows), cleans them, flags suspicious payments, and measures how good the flags are.

**The data is synthetic.** `pipeline/generate.py` invents every customer, merchant and transaction. No real
bank, shop or person is involved. Built with AI assistance (Claude Code).

## The main finding

| Approach | Alerts per day | Alerts that were really fraud | Share of stolen rands caught |
|---|---|---|---|
| Three pattern rules | 4.3 | 83% | 77% |
| Pattern rules + "unusual amount" rule | 26.9 | 16% | 88% |

Adding the "unusual amount" rule catches another 10% of the stolen money, but the fraud team gets six times
as many alerts and most are false. I would run the pattern rules as alerts that block a payment, and send
"unusual amount" to a lower-priority queue.

What still gets through: single online purchases with stolen card details (17% of the rands caught) and
cloned cards (56%). The "impossible travel" rule rarely fires, because most customers don't tap their card
in the three hours before the clone is used.

All query results: [analysis/results.md](analysis/results.md)

## The report

![Fraud overview](docs/report-page-1.png)
![Rule quality](docs/report-page-2.png)
![Customer spending](docs/report-page-3.png)

The clock, map, calendar and small charts are drawn by DAX measures (in the `Graphics` folder of the model), so the
report needs no custom visuals. They respond to the filters like any other chart.

## How it works

```
daily CSV files -> bronze (as received) -> silver (cleaned, tested) -> gold (flags, facts, dimensions) -> SQL analysis + Power BI
     Python              DuckDB                     dbt                          dbt
```

| Layer | What happens |
|---|---|
| Bronze | Each file is loaded once, all as text, with its file name. Re-running loads only new files. |
| Silver | Fixes three amount formats, two date formats and 20+ province spellings. Removes duplicates. Unusable rows go to `rejected_transactions` with a reason. |
| Gold | `fct_transactions` with customer, merchant and date tables around it, plus `fct_fraud_flags` and `rule_performance`. |

The tests include one that accounts for every row: rows in = clean + rejected + duplicates.

GitHub Actions rebuilds everything from scratch on every push, runs the pipeline twice to prove no file loads
twice, and fails if the results differ from the published ones.

## The same pipeline on Databricks

`databricks/` holds a second version in PySpark, run as a four-step job on serverless compute (Free Edition).

| Step | What happens |
|---|---|
| Bronze | Auto Loader reads the daily files into a Delta table and remembers which ones it has loaded |
| Silver | The same cleaning, in PySpark |
| Gold | The same four rules, using window functions and a self-join |
| Checks | Stops the job if a row goes missing, or if any rule gives a different result from the dbt version |

With the [Databricks CLI](https://docs.databricks.com/dev-tools/cli/) installed and `python run.py` already run (it makes the data):

```
databricks auth login --host <your workspace address>
databricks schemas create bank_bronze workspace
databricks volumes create workspace bank_bronze raw MANAGED
databricks volumes create workspace bank_bronze checkpoints MANAGED
databricks fs cp -r data/raw dbfs:/Volumes/workspace/bank_bronze/raw
cd databricks
databricks bundle deploy
databricks bundle run bank_pipeline
```

## The fraud rules

| Rule | Fires when |
|---|---|
| Card testing | 3+ online payments of R50 or less within an hour, then one of R1,000 or more |
| Impossible travel | The card is used in person in two places that would need over 800 km/h to travel between |
| Night-time new beneficiary | Between 00:00 and 05:00, 10%+ of monthly income goes to someone first paid in the last day |
| Unusual amount | A card purchase of R2,000+ that is far above the customer's last 60 days (5 standard deviations) |

Each rule uses only information available at that moment, so it could run live.

## Limits

- Planted fraud only starts on 21 June, so June looks quieter than the other months.
- I planted the fraud patterns and also wrote the rules, so the scores are better than they would be on real data.
  To make it less easy, the data includes innocent look-alikes (gaming purchases, late-night payments, big
  planned purchases, trips) and one kind of fraud that no rule targets.
- Every fraud is eventually reported here. In real life some never is.
- Distances are between each province's main city, not exact locations.

## Run it

Tested with Python 3.13 on Windows.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

To open the report, open `powerbi/BankFraud.pbip` in Power BI Desktop. Under Transform data > Edit parameters, set
`DataFolder` to the full path of this project's `data\powerbi` folder, then press Refresh. The report is saved as a
Power BI Project, so the data model and DAX measures are readable text files in `powerbi/BankFraud.SemanticModel`.
