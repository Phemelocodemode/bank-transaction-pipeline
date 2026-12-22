-- Which kinds of fraud do we catch, and which slip through?
select fraud_type, count(*) as transactions, count(*) filter (is_flagged) as caught,
       round(100.0 * count(*) filter (is_flagged) / count(*), 1) as caught_pct,
       sum(amount) as rand_lost, coalesce(sum(amount) filter (is_flagged), 0) as rand_caught,
       round(100.0 * coalesce(sum(amount) filter (is_flagged), 0) / sum(amount), 1) as rand_caught_pct
from {{ ref('fct_transactions') }} where is_fraud group by 1
