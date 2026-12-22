# Bank transaction pipeline with fraud flags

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

## How it works

```
daily CSV files -> bronze (as received) -> silver (cleaned, tested) -> gold (flags, facts, dimensions) -> SQL analysis
     Python              DuckDB                     dbt                          dbt
```

| Layer | What happens |
|---|---|
| Bronze | Each file is loaded once, all as text, with its file name. Re-running loads only new files. |
| Silver | Fixes three amount formats, two date formats and 20+ province spellings. Removes duplicates. Unusable rows go to `rejected_transactions` with a reason. |
| Gold | `fct_transactions` with customer, merchant and date tables around it, plus `fct_fraud_flags` and `rule_performance`. |

The tests include one that accounts for every row: rows in = clean + rejected + duplicates.

## The fraud rules

| Rule | Fires when |
|---|---|
| Card testing | 3+ online payments of R50 or less within an hour, then one of R1,000 or more |
| Impossible travel | The card is used in person in two places that would need over 800 km/h to travel between |
| Night-time new beneficiary | Between 00:00 and 05:00, 10%+ of monthly income goes to someone first paid in the last day |
| Unusual amount | A card purchase of R2,000+ that is far above the customer's last 60 days (5 standard deviations) |

Each rule uses only information available at that moment, so it could run live.

## Limits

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
