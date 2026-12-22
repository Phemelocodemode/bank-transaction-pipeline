# Query results

Made by `analysis/run_analysis.py` from `questions.sql`. Synthetic data.

## Q1: How good is each fraud rule?

| rule_name | flagged | correct | false_alarms | precision_pct | recall_pct | rand_caught | rand_recall_pct |
|---|---|---|---|---|---|---|---|
| ALL RULES TOGETHER | 4,919 | 810 | 4,109 | 16.5 | 43.2 | 5,744,001.18 | 87.6 |
| night_new_beneficiary | 495 | 378 | 117 | 76.4 | 20.1 | 2,848,753.48 | 43.4 |
| unusual_amount | 4,305 | 333 | 3,972 | 7.7 | 17.7 | 2,343,495.41 | 35.7 |
| card_testing | 269 | 269 | 0 | 100.0 | 14.3 | 2,176,890.77 | 33.2 |
| impossible_travel | 30 | 10 | 20 | 33.3 | 0.5 | 36,252.32 | 0.6 |

## Q2: Which kinds of fraud get through?

| fraud_type | transactions | caught | caught_pct | rand_lost | rand_caught | rand_caught_pct |
|---|---|---|---|---|---|---|
| account_takeover | 390 | 378 | 96.9 | 2,943,431.10 | 2,848,753.48 | 96.8 |
| card_testing | 972 | 270 | 27.8 | 2,207,840.19 | 2,187,440.60 | 99.1 |
| cloned_card | 355 | 147 | 41.4 | 1,202,064.77 | 674,235.48 | 56.1 |
| stolen_card_details | 160 | 15 | 9.4 | 203,264.57 | 33,571.62 | 16.5 |

## Q3: What happens if the "unusual amount" rule is stricter? (alerts per day vs rand caught, by minimum size of purchase)

| min_amount | flagged | alerts_per_day | precision_pct | rand_caught |
|---|---|---|---|---|
| 2,000 | 4,305 | 23.5 | 7.7 | 2,343,495.41 |
| 4,000 | 2,454 | 13.4 | 10.6 | 2,133,185.04 |
| 6,000 | 1,451 | 7.9 | 11.6 | 1,672,639.51 |
| 8,000 | 924 | 5.0 | 12.7 | 1,319,902.76 |
| 10,000 | 634 | 3.5 | 13.4 | 1,024,231.07 |

## Q4: Fraud caught by the three pattern rules alone, without "unusual amount"

| flagged | alerts_per_day | precision_pct | rand_recall_pct |
|---|---|---|---|
| 794 | 4.3 | 82.7 | 77.2 |

## Q5: When does fraud happen, compared with normal spending?

| time_of_day | transactions | fraud | fraud_rand | fraud_per_10k |
|---|---|---|---|---|
| 00:00-04:59 | 7,613 | 536 | 3,220,544.48 | 704.1 |
| 05:00-11:59 | 179,418 | 436 | 1,190,443.63 | 24.3 |
| 12:00-17:59 | 276,811 | 487 | 1,148,605.84 | 17.6 |
| 18:00-23:59 | 155,120 | 418 | 997,006.68 | 26.9 |

## Q6: Which channel carries the most fraud?

| channel | transactions | rand | fraud | fraud_rand | fraud_rand_per_r10k |
|---|---|---|---|---|---|
| EFT | 74,582 | 67,009,936.40 | 390 | 2,943,431.10 | 439.3 |
| ONLINE | 122,909 | 41,618,377.60 | 1,132 | 2,411,104.76 | 579.3 |
| POS | 372,268 | 157,528,201.10 | 355 | 1,202,064.77 | 76.3 |
| ATM | 49,203 | 31,596,150.00 | 0 | 0.00 | 0.0 |

## Q7: How long until fraud is reported?

| fraud_type | avg_days_to_report | slowest |
|---|---|---|
| account_takeover | 10.6 | 21 |
| card_testing | 10.3 | 21 |
| cloned_card | 10.4 | 21 |
| stolen_card_details | 9.9 | 21 |

## Q8: How much more do people spend around payday, and on Black Friday?

| period | days | rand_per_day |
|---|---|---|
| Black Friday | 1 | 3,164,686.0 |
| Payday period (25th-4th) | 62 | 1,412,983.0 |
| Rest of the month | 120 | 873,655.0 |
