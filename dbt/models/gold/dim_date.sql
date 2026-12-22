select d::date as date, year(d) as year, month(d) as month_number, strftime(d, '%b %Y') as month_name,
       date_trunc('month', d)::date as month_start, isodow(d) as weekday_number, strftime(d, '%a') as weekday,
       isodow(d) >= 6 as is_weekend, (day(d) >= 25 or day(d) <= 4) as is_payday_period
from generate_series((select min(transaction_date) from {{ ref('fct_transactions') }})::timestamp,
                     (select max(transaction_date) from {{ ref('fct_transactions') }})::timestamp, interval 1 day) as s(d)
