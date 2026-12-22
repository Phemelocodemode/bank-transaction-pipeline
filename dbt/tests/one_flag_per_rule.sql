select transaction_id, rule_name from {{ ref('fct_fraud_flags') }} group by all having count(*) > 1
