-- Rows in = clean + rejected + duplicates, checked against the generator's own count. Returns a row only if something is off.
with n as (
    select (select count(*) from {{ source('bronze', 'transactions') }}) as bronze,
           (select count(*) from {{ ref('stg_transactions') }}) as clean,
           (select count(*) from {{ ref('rejected_transactions') }}) as rejected,
           (select count(*) from {{ ref('fct_transactions') }}) as gold
)
select * from n, {{ source('bronze', 'manifest') }} m
where bronze <> m.rows_written or clean + rejected <> m.real_transactions
   or rejected <> m.broken or bronze - clean - rejected <> m.duplicates or gold <> clean
