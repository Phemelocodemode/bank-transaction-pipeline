-- How good is each rule? precision = of what it flagged, how much was fraud. recall = of all fraud, how much it caught.
with fraud as (select count(*) n, sum(amount) rand from {{ ref('fct_transactions') }} where is_fraud),
hits as (
    select f.rule_name, t.is_fraud, t.amount from {{ ref('fct_fraud_flags') }} f join {{ ref('fct_transactions') }} t using (transaction_id)
    union all
    select 'ALL RULES TOGETHER', is_fraud, amount from {{ ref('fct_transactions') }} where is_flagged
)
select rule_name, count(*) as flagged, count(*) filter (is_fraud) as correct, count(*) filter (not is_fraud) as false_alarms,
       round(100.0 * count(*) filter (is_fraud) / count(*), 1) as precision_pct,
       round(100.0 * count(*) filter (is_fraud) / any_value(fraud.n), 1) as recall_pct,
       coalesce(sum(amount) filter (is_fraud), 0) as rand_caught,
       round(100.0 * coalesce(sum(amount) filter (is_fraud), 0) / any_value(fraud.rand), 1) as rand_recall_pct
from hits cross join fraud group by 1
