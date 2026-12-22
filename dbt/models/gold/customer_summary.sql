select customer_id, count(*) as transactions, max(transaction_date) as last_transaction,
       coalesce(sum(amount) filter (direction = 'DEBIT' and status = 'APPROVED'), 0) as total_spent,
       coalesce(sum(amount) filter (channel = 'ONLINE' and status = 'APPROVED'), 0) as online_spent,
       count(*) filter (status = 'DECLINED') as declined, count(*) filter (is_flagged) as flagged,
       count(*) filter (is_fraud) as fraud_transactions, coalesce(sum(amount) filter (is_fraud), 0) as fraud_rand
from {{ ref('fct_transactions') }} group by 1
