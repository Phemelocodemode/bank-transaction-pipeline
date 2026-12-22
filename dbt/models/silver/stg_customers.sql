select c.customer_id, a.account_id, a.account_type, c.segment, c.age::int as age, c.home_province,
       c.monthly_income::decimal(12, 2) as monthly_income, c.joined_date::date as joined_date
from {{ source('bronze', 'customers') }} c
join {{ source('bronze', 'accounts') }} a using (customer_id)
