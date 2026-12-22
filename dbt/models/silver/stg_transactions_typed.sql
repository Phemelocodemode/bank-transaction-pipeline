-- Turn the raw text into proper types and keep one copy of each transaction.
-- Rows that can't be used are labelled with a reason here; the next two models split them.
with one_copy as (
    select *
    from {{ source('bronze', 'transactions') }}
    qualify row_number() over (partition by transaction_id order by source_file) = 1
),
typed as (
    select
        transaction_id,
        nullif(trim(account_id), '') as account_id,
        coalesce(try_strptime(transaction_ts, '%Y-%m-%d %H:%M:%S'),
                 try_strptime(transaction_ts, '%d/%m/%Y %H:%M:%S')) as transaction_ts,
        channel,
        direction,
        -- "R 1 234.50", "1234,50" and "1234.50" all become 1234.50
        try_cast(replace(regexp_replace(amount, '[R\s]', '', 'g'), ',', '.') as decimal(12, 2)) as amount,
        nullif(merchant_id, '') as merchant_id,
        nullif(beneficiary_id, '') as beneficiary_id,
        case regexp_replace(lower(trim(coalesce(province, ''))), '[^a-z]', '', 'g')
            when 'gauteng' then 'Gauteng'             when 'gp' then 'Gauteng'
            when 'westerncape' then 'Western Cape'    when 'wc' then 'Western Cape'  when 'wcape' then 'Western Cape'
            when 'kwazulunatal' then 'KwaZulu-Natal'  when 'kzn' then 'KwaZulu-Natal'
            when 'easterncape' then 'Eastern Cape'    when 'ec' then 'Eastern Cape'  when 'ecape' then 'Eastern Cape'
            when 'limpopo' then 'Limpopo'             when 'lp' then 'Limpopo'
            when 'mpumalanga' then 'Mpumalanga'       when 'mp' then 'Mpumalanga'
            when 'northwest' then 'North West'        when 'nw' then 'North West'
            when 'freestate' then 'Free State'        when 'fs' then 'Free State'
            when 'northerncape' then 'Northern Cape'  when 'nc' then 'Northern Cape' when 'ncape' then 'Northern Cape'
            when '' then null
            else 'UNMAPPED'
        end as province,
        status,
        source_file,
        amount as raw_amount
    from one_copy
)
select
    *,
    case when account_id is null then 'missing account'
         when amount is null then 'unreadable amount'
         when transaction_ts is null then 'unreadable date' end as reject_reason
from typed
