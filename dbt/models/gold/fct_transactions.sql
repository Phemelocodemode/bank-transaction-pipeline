-- The main table: one row per clean transaction, with what our rules said and what turned out to be true.
with flags as (
    select transaction_id, count(*) as rules_fired, string_agg(rule_name, ', ' order by rule_name) as rules
    from {{ ref('fct_fraud_flags') }}
    group by 1
)
select
    t.transaction_id, t.transaction_ts, t.transaction_ts::date as transaction_date, hour(t.transaction_ts) as transaction_hour,
    c.customer_id, t.account_id, coalesce(t.merchant_id, case when t.channel in ('POS', 'ONLINE') then 'UNKNOWN' else 'NONE' end) as merchant_id,
    t.beneficiary_id, t.channel, t.direction, t.status, t.province, t.amount,
    f.transaction_id is not null as is_flagged,
    coalesce(f.rules_fired, 0) as rules_fired, f.rules,
    r.transaction_id is not null as is_fraud, r.fraud_type, r.reported_date
from {{ ref('stg_transactions') }} t
join {{ ref('stg_customers') }} c using (account_id)
left join flags f using (transaction_id)
left join {{ ref('stg_fraud_reports') }} r using (transaction_id)
