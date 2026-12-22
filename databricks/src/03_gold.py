# Databricks notebook source
# MAGIC %md
# MAGIC # Gold: fraud flags and the tables people use
# MAGIC The same four rules as the dbt version, written in PySpark. Each rule looks only at that moment
# MAGIC and earlier, so it could run live.

# COMMAND ----------

from functools import reduce

from pyspark.sql import Window
from pyspark.sql import functions as F

dbutils.widgets.text("catalog", "workspace")
catalog = dbutils.widgets.get("catalog")
silver, gold = f"{catalog}.bank_silver", f"{catalog}.bank_gold"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {gold}")

HOUR, DAY = 3600, 86400
transactions = spark.table(f"{silver}.transactions")
customers = spark.table(f"{silver}.customers")

payments = (
    transactions.filter("direction = 'DEBIT' AND channel <> 'DEBIT_ORDER'")
    .join(customers.select("account_id", "monthly_income"), "account_id")
    .withColumn("seconds", F.col("transaction_ts").cast("long"))  # lets windows look back by time, not by rows
)


def look_back(*keys, start, end=0):
    return Window.partitionBy(*keys).orderBy("seconds").rangeBetween(-start, -end)


def flag(df, rule):
    return df.select("transaction_id", F.lit(rule).alias("rule_name"))

# COMMAND ----------

# Rule 1: three or more tiny online payments in the past hour, then a big one.
tiny = F.when((F.col("channel") == "ONLINE") & (F.col("amount") <= 50), 1)
card_testing = flag(
    payments.withColumn("tiny_payments", F.count(tiny).over(look_back("account_id", start=HOUR)))
    .filter("channel = 'ONLINE' AND amount >= 1000 AND tiny_payments >= 3"), "card_testing")

# Rule 2: card used in person in two places too far apart for the time between them.
in_person = payments.filter("channel IN ('POS', 'ATM')").join(F.broadcast(spark.table(f"{silver}.provinces")), "province") \
    .select("transaction_id", "account_id", "province", "seconds", "latitude", "longitude")
a, b = in_person.alias("a"), in_person.alias("b")
km = F.expr("""2 * 6371 * asin(sqrt(
        power(sin(radians(b.latitude - a.latitude) / 2), 2)
        + cos(radians(a.latitude)) * cos(radians(b.latitude)) * power(sin(radians(b.longitude - a.longitude) / 2), 2)))""")
impossible_travel = flag(
    b.join(a, F.expr(f"""a.account_id = b.account_id AND a.province <> b.province
                         AND a.seconds < b.seconds AND a.seconds >= b.seconds - {3 * HOUR}"""))
    # further than a passenger jet (800 km/h) could fly in that time; multiplied out so Spark never divides by zero
    .filter(km > 800 * (F.col("b.seconds") - F.col("a.seconds")) / HOUR)
    .select("b.transaction_id").distinct(), "impossible_travel")

# Rule 3: between midnight and 5am, a tenth of a month's income or more goes to someone first paid in the last day.
night_new_beneficiary = flag(
    payments.filter("channel = 'EFT'")
    .withColumn("first_paid", F.min("seconds").over(Window.partitionBy("account_id", "beneficiary_id")))
    .withColumn("paid_past_hour", F.sum("amount").over(look_back("account_id", "beneficiary_id", start=HOUR)))
    .filter(f"hour(transaction_ts) < 5 AND seconds < first_paid + {DAY} AND paid_past_hour >= 0.10 * monthly_income"),
    "night_new_beneficiary")

# Rule 4: a card purchase far above what this customer normally spends.
last_60_days = look_back("account_id", start=60 * DAY, end=1)
spend = F.col("amount").cast("double")
unusual_amount = flag(
    payments.filter("channel IN ('POS', 'ONLINE')")
    .withColumn("n_before", F.count("*").over(last_60_days))
    .withColumn("avg_before", F.avg(spend).over(last_60_days))
    .withColumn("sd_before", F.stddev_samp(spend).over(last_60_days))
    .filter("n_before >= 15 AND amount >= 2000 AND amount > avg_before + 5 * sd_before"), "unusual_amount")

reduce(lambda x, y: x.unionByName(y), [card_testing, impossible_travel, night_new_beneficiary, unusual_amount]) \
    .write.mode("overwrite").saveAsTable(f"{gold}.fct_fraud_flags")

# COMMAND ----------

flags = spark.table(f"{gold}.fct_fraud_flags").groupBy("transaction_id").agg(
    F.count("*").alias("rules_fired"), F.concat_ws(", ", F.array_sort(F.collect_list("rule_name"))).alias("rules"))
reports = spark.table(f"{silver}.fraud_reports")

(
    transactions.join(customers.select("account_id", "customer_id"), "account_id")
    .join(flags, "transaction_id", "left")
    .join(reports, "transaction_id", "left")
    .withColumn("transaction_date", F.to_date("transaction_ts"))
    .withColumn("transaction_hour", F.hour("transaction_ts"))
    .withColumn("merchant_id", F.coalesce("merchant_id", F.when(F.col("channel").isin("POS", "ONLINE"), "UNKNOWN").otherwise("NONE")))
    .withColumn("is_flagged", F.col("rules_fired").isNotNull())
    .withColumn("rules_fired", F.coalesce("rules_fired", F.lit(0)))
    .withColumn("is_fraud", F.col("fraud_type").isNotNull())
    .drop("source_file")
    .write.mode("overwrite").saveAsTable(f"{gold}.fct_transactions")
)

# COMMAND ----------

# How good is each rule? precision = of what it flagged, how much was fraud. recall = of all fraud, how much it caught.
fct = spark.table(f"{gold}.fct_transactions")
fraud = fct.filter("is_fraud").agg(F.count("*").alias("fraud_n"), F.sum("amount").alias("fraud_rand"))
hits = spark.table(f"{gold}.fct_fraud_flags").join(fct.select("transaction_id", "is_fraud", "amount"), "transaction_id") \
    .select("rule_name", "is_fraud", "amount") \
    .unionByName(fct.filter("is_flagged").select(F.lit("ALL RULES TOGETHER").alias("rule_name"), "is_fraud", "amount"))

(
    hits.groupBy("rule_name").agg(
        F.count("*").alias("flagged"),
        F.count(F.when(F.col("is_fraud"), 1)).alias("correct"),
        F.coalesce(F.sum(F.when(F.col("is_fraud"), F.col("amount"))), F.lit(0)).alias("rand_caught"))
    .crossJoin(fraud)
    .selectExpr("rule_name", "flagged", "correct", "flagged - correct AS false_alarms",
                "round(100 * correct / flagged, 1) AS precision_pct", "round(100 * correct / fraud_n, 1) AS recall_pct",
                "rand_caught", "round(100 * rand_caught / fraud_rand, 1) AS rand_recall_pct")
    .write.mode("overwrite").saveAsTable(f"{gold}.rule_performance")
)
display(spark.table(f"{gold}.rule_performance").orderBy(F.desc("rand_recall_pct")))
