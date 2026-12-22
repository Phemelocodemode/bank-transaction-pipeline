select merchant_id, merchant_name, brand, category, province from {{ source('bronze', 'merchants') }}
