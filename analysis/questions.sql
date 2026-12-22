-- Q1: How good is each fraud rule?
select * from gold.rule_performance order by rand_recall_pct desc;

-- Q2: Which kinds of fraud get through?
select * from gold.fraud_type_coverage order by rand_lost desc;

-- Q3: What happens if the "unusual amount" rule is stricter? (alerts per day vs rand caught, by minimum size of purchase)
select m as min_amount, count(*) as flagged, round(count(*) / 183.0, 1) as alerts_per_day,
       round(100.0 * count(*) filter (is_fraud) / count(*), 1) as precision_pct,
       coalesce(sum(amount) filter (is_fraud), 0) as rand_caught
from gold.fct_transactions, (values (2000), (4000), (6000), (8000), (10000)) v(m)
where contains(coalesce(rules, ''), 'unusual_amount') and amount >= m
group by 1 order by 1;

-- Q4: Fraud caught by the three pattern rules alone, without "unusual amount"
select count(*) as flagged, round(count(*) / 183.0, 1) as alerts_per_day,
       round(100.0 * count(*) filter (is_fraud) / count(*), 1) as precision_pct,
       round(100.0 * sum(amount) filter (is_fraud) / (select sum(amount) from gold.fct_transactions where is_fraud), 1) as rand_recall_pct
from gold.fct_transactions where is_flagged and rules <> 'unusual_amount';

-- Q5: When does fraud happen, compared with normal spending?
select case when transaction_hour < 5 then '00:00-04:59' when transaction_hour < 12 then '05:00-11:59'
            when transaction_hour < 18 then '12:00-17:59' else '18:00-23:59' end as time_of_day,
       count(*) as transactions, count(*) filter (is_fraud) as fraud, sum(amount) filter (is_fraud) as fraud_rand,
       round(10000.0 * count(*) filter (is_fraud) / count(*), 1) as fraud_per_10k
from gold.fct_transactions where channel in ('POS', 'ONLINE', 'ATM', 'EFT') group by 1 order by 1;

-- Q6: Which channel carries the most fraud?
select channel, count(*) as transactions, sum(amount) as rand, count(*) filter (is_fraud) as fraud,
       coalesce(sum(amount) filter (is_fraud), 0) as fraud_rand,
       round(10000.0 * coalesce(sum(amount) filter (is_fraud), 0) / sum(amount), 1) as fraud_rand_per_r10k
from gold.fct_transactions where channel in ('POS', 'ONLINE', 'ATM', 'EFT') group by 1 order by fraud_rand desc;

-- Q7: How long until fraud is reported?
select fraud_type, round(avg(date_diff('day', transaction_date, reported_date)), 1) as avg_days_to_report, max(date_diff('day', transaction_date, reported_date)) as slowest
from gold.fct_transactions where is_fraud group by 1 order by 1;

-- Q8: How much more do people spend around payday, and on Black Friday?
select case when d.date = date '2026-11-27' then 'Black Friday' when d.is_payday_period then 'Payday period (25th-4th)' else 'Rest of the month' end as period,
       count(distinct d.date) as days, round(sum(t.amount) / count(distinct d.date)) as rand_per_day
from gold.fct_transactions t join gold.dim_date d on d.date = t.transaction_date
where t.channel in ('POS', 'ONLINE') and t.status = 'APPROVED' group by 1 order by rand_per_day desc;
