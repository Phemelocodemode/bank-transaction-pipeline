-- One row per transaction per rule that fired.
-- Every rule looks only at that moment and earlier, never at the future or at the fraud reports,
-- so it could run live.
with t as (
    select t.*, c.monthly_income
    from {{ ref('stg_transactions') }} t
    join {{ ref('stg_customers') }} c using (account_id)
    where t.direction = 'DEBIT' and t.channel <> 'DEBIT_ORDER'
),

-- Rule 1: three or more tiny online payments in the past hour, then a big one.
card_testing as (
    select transaction_id, 'card_testing' as rule_name
    from (
        select *, count(*) filter (channel = 'ONLINE' and amount <= 50) over (
            partition by account_id order by transaction_ts
            range between interval 1 hour preceding and current row) as tiny_payments
        from t
    )
    where channel = 'ONLINE' and amount >= 1000 and tiny_payments >= 3
),

-- Rule 2: card used in person in two places too far apart for the time between them.
in_person as (
    select t.*, p.latitude, p.longitude
    from t join {{ ref('provinces') }} p using (province)
    where t.channel in ('POS', 'ATM')
),
impossible_travel as (
    select distinct b.transaction_id, 'impossible_travel' as rule_name
    from in_person b
    join in_person a
      on a.account_id = b.account_id
     and a.province <> b.province
     and a.transaction_ts < b.transaction_ts
     and a.transaction_ts >= b.transaction_ts - interval 3 hours
    where 2 * 6371 * asin(sqrt(
              power(sin(radians(b.latitude - a.latitude) / 2), 2)
              + cos(radians(a.latitude)) * cos(radians(b.latitude)) * power(sin(radians(b.longitude - a.longitude) / 2), 2)
          )) / (date_diff('second', a.transaction_ts, b.transaction_ts) / 3600.0) > 800  -- km/h, about a passenger jet
),

-- Rule 3: between midnight and 5am, a tenth of a month's income or more goes to someone first paid in the last day.
night_new_beneficiary as (
    select transaction_id, 'night_new_beneficiary' as rule_name
    from (
        select *,
            min(transaction_ts) over (partition by account_id, beneficiary_id) as first_paid,
            sum(amount) over (partition by account_id, beneficiary_id order by transaction_ts
                              range between interval 1 hour preceding and current row) as paid_past_hour
        from t where channel = 'EFT'
    )
    where hour(transaction_ts) < 5
      and transaction_ts < first_paid + interval 24 hours
      and paid_past_hour >= 0.10 * monthly_income
),

-- Rule 4: a card purchase far above what this customer normally spends.
unusual_amount as (
    select transaction_id, 'unusual_amount' as rule_name
    from (
        select *, count(*) over w as n_before, avg(amount) over w as avg_before, stddev_samp(amount) over w as sd_before
        from t where channel in ('POS', 'ONLINE')
        window w as (partition by account_id order by transaction_ts
                     range between interval 60 days preceding and interval 1 second preceding)
    )
    where n_before >= 15 and amount >= 2000 and amount > avg_before + 5 * sd_before
)

select * from card_testing
union all select * from impossible_travel
union all select * from night_new_beneficiary
union all select * from unusual_amount
