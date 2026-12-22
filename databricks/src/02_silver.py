# Databricks notebook source
# MAGIC %md
# MAGIC # Silver: clean and typed
# MAGIC Fixes amounts, dates and province spellings, keeps one copy of each transaction,
# MAGIC and sets unusable rows aside with a reason.

# COMMAND ----------

from pyspark.sql import Window
from pyspark.sql import functions as F

dbutils.widgets.text("catalog", "workspace")
catalog = dbutils.widgets.get("catalog")
bronze, silver = f"{catalog}.bank_bronze", f"{catalog}.bank_silver"
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {silver}")

# COMMAND ----------

# main city of each province, used for the distance check in gold
provinces = [
    ("Gauteng", "Johannesburg", -26.20, 28.05, ["gauteng", "gp"]),
    ("Western Cape", "Cape Town", -33.92, 18.42, ["westerncape", "wc", "wcape"]),
    ("KwaZulu-Natal", "Durban", -29.86, 31.02, ["kwazulunatal", "kzn"]),
    ("Eastern Cape", "Gqeberha", -33.96, 25.60, ["easterncape", "ec", "ecape"]),
    ("Limpopo", "Polokwane", -23.90, 29.45, ["limpopo", "lp"]),
    ("Mpumalanga", "Mbombela", -25.47, 30.97, ["mpumalanga", "mp"]),
    ("North West", "Rustenburg", -25.67, 27.24, ["northwest", "nw"]),
    ("Free State", "Bloemfontein", -29.12, 26.21, ["freestate", "fs"]),
    ("Northern Cape", "Kimberley", -28.74, 24.76, ["northerncape", "nc", "ncape"]),
]
spark.createDataFrame([p[:4] for p in provinces], "province STRING, main_city STRING, latitude DOUBLE, longitude DOUBLE") \
    .write.mode("overwrite").saveAsTable(f"{silver}.provinces")
spellings = spark.createDataFrame([(s, p[0]) for p in provinces for s in p[4]], "spelling STRING, clean_province STRING")

# COMMAND ----------

first_seen = Window.partitionBy("transaction_id").orderBy("source_file")

typed = (
    spark.table(f"{bronze}.transactions")
    .withColumn("copy_number", F.row_number().over(first_seen))
    .filter("copy_number = 1")
    .withColumn("raw_amount", F.col("amount"))
    .withColumn("account_id", F.expr("nullif(trim(account_id), '')"))
    .withColumn("transaction_ts", F.expr("""coalesce(try_to_timestamp(transaction_ts, 'yyyy-MM-dd HH:mm:ss'),
                                                     try_to_timestamp(transaction_ts, 'dd/MM/yyyy HH:mm:ss'))"""))
    # "R 1 234.50", "1234,50" and "1234.50" all become 1234.50
    .withColumn("amount", F.expr("try_cast(replace(regexp_replace(amount, '[R ]', ''), ',', '.') AS DECIMAL(12, 2))"))
    .withColumn("merchant_id", F.expr("nullif(merchant_id, '')"))
    .withColumn("beneficiary_id", F.expr("nullif(beneficiary_id, '')"))
    .withColumn("spelling", F.regexp_replace(F.lower(F.coalesce("province", F.lit(""))), "[^a-z]", ""))
    .join(F.broadcast(spellings), "spelling", "left")
    .withColumn("province", F.when(F.col("spelling") == "", None).otherwise(F.coalesce("clean_province", F.lit("UNMAPPED"))))
    .withColumn("reject_reason", F.when(F.col("account_id").isNull(), "missing account")
                                  .when(F.col("amount").isNull(), "unreadable amount")
                                  .when(F.col("transaction_ts").isNull(), "unreadable date"))
    .drop("copy_number", "spelling", "clean_province", "loaded_at")
)

typed.filter("reject_reason IS NULL").drop("reject_reason", "raw_amount") \
    .write.mode("overwrite").saveAsTable(f"{silver}.transactions")
typed.filter("reject_reason IS NOT NULL").write.mode("overwrite").saveAsTable(f"{silver}.rejected_transactions")

# COMMAND ----------

customers = spark.table(f"{bronze}.customers").join(spark.table(f"{bronze}.accounts"), "customer_id").selectExpr(
    "customer_id", "account_id", "account_type", "segment", "CAST(age AS INT) AS age", "home_province",
    "CAST(monthly_income AS DECIMAL(12, 2)) AS monthly_income", "CAST(joined_date AS DATE) AS joined_date")
customers.write.mode("overwrite").saveAsTable(f"{silver}.customers")

spark.table(f"{bronze}.merchants").write.mode("overwrite").saveAsTable(f"{silver}.merchants")
spark.table(f"{bronze}.fraud_reports").selectExpr("transaction_id", "fraud_type", "CAST(reported_date AS DATE) AS reported_date") \
    .write.mode("overwrite").saveAsTable(f"{silver}.fraud_reports")
