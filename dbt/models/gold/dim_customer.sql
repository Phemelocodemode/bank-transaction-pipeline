select customer_id, account_type, segment, age,
       case when age < 25 then 'Under 25' when age < 35 then '25-34' when age < 50 then '35-49' when age < 65 then '50-64' else '65+' end as age_band,
       home_province, monthly_income, joined_date
from {{ ref('stg_customers') }}
