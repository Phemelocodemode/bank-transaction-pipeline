select transaction_id, fraud_type, reported_date::date as reported_date from {{ source('bronze', 'fraud_reports') }}
