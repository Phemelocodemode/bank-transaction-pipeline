select * exclude (reject_reason, raw_amount)
from {{ ref('stg_transactions_typed') }}
where reject_reason is null
