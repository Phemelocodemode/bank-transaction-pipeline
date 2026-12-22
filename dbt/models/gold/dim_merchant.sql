select merchant_id, merchant_name, brand, category, province as merchant_province from {{ ref('stg_merchants') }}
union all select 'UNKNOWN', 'Unknown merchant', 'Unknown', 'Unknown', null
union all select 'NONE', 'Not a card purchase', 'Not a card purchase', 'Not a card purchase', null
