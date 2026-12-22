# Databricks notebook source
# MAGIC %md
# MAGIC # Checks: stop the job if anything is off
# MAGIC The last check compares this PySpark version with the dbt version. Same data, same rules, so the answers must match.

# COMMAND ----------

dbutils.widgets.text("catalog", "workspace")
c = dbutils.widgets.get("catalog")
problems = []


def check(name, passed, detail=""):
    print("PASS" if passed else "FAIL", name, detail)
    if not passed:
        problems.append(name)


def one(sql):
    return spark.sql(sql).first()[0]

# COMMAND ----------

m = spark.table(f"{c}.bank_bronze.manifest").first()
n = {t: one(f"SELECT count(*) FROM {c}.{t}") for t in
     ["bank_bronze.transactions", "bank_silver.transactions", "bank_silver.rejected_transactions", "bank_gold.fct_transactions"]}
raw, clean, rejected, fact = n.values()
check("every row accounted for", raw == m.rows_written and clean + rejected == m.real_transactions and rejected == m.broken
      and raw - clean - rejected == m.duplicates and fact == clean, str(n))

check("transaction_id is unique", one(f"SELECT count(*) - count(DISTINCT transaction_id) FROM {c}.bank_gold.fct_transactions") == 0)
check("amounts are positive", one(f"SELECT count(*) FROM {c}.bank_silver.transactions WHERE amount <= 0") == 0)
check("provinces are known", one(f"SELECT count(*) FROM {c}.bank_silver.transactions WHERE province = 'UNMAPPED'") == 0)
check("merchants exist", one(f"""SELECT count(*) FROM {c}.bank_gold.fct_transactions t LEFT ANTI JOIN {c}.bank_silver.merchants USING (merchant_id)
                                 WHERE merchant_id NOT IN ('UNKNOWN', 'NONE')""") == 0)
check("one flag per rule", one(f"""SELECT count(*) FROM (SELECT 1 FROM {c}.bank_gold.fct_fraud_flags
                                   GROUP BY transaction_id, rule_name HAVING count(*) > 1)""") == 0)

# COMMAND ----------

# (flagged, correct) per rule, from analysis/results.md in the dbt version. Update these if the data or rules change.
dbt = {"card_testing": (269, 269), "night_new_beneficiary": (495, 378), "impossible_travel": (30, 10),
       "unusual_amount": (4305, 333), "ALL RULES TOGETHER": (4919, 810)}
here = {r.rule_name: (r.flagged, r.correct) for r in spark.table(f"{c}.bank_gold.rule_performance").collect()}
check("same results as the dbt version", here == dbt, "" if here == dbt else f"here {here}, dbt {dbt}")

if problems:
    raise Exception("Checks failed: " + ", ".join(problems))
