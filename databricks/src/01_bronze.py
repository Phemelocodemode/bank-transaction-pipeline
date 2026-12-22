# Databricks notebook source
# MAGIC %md
# MAGIC # Bronze: load the raw files as they arrived
# MAGIC Auto Loader remembers which daily files it has already loaded, so running this again only picks up new ones.

# COMMAND ----------

from pyspark.sql import functions as F

dbutils.widgets.text("catalog", "workspace")
catalog = dbutils.widgets.get("catalog")
raw = f"/Volumes/{catalog}/bank_bronze/raw"
checkpoint = f"/Volumes/{catalog}/bank_bronze/checkpoints/transactions"

# COMMAND ----------

columns = ["transaction_id", "account_id", "transaction_ts", "channel", "direction",
           "amount", "merchant_id", "beneficiary_id", "province", "status"]

(
    spark.readStream.format("cloudFiles")
    .option("cloudFiles.format", "csv")
    .option("header", True)
    .schema(", ".join(f"{c} STRING" for c in columns))  # everything as text: bronze changes nothing
    .load(f"{raw}/transactions")
    .select("*", F.col("_metadata.file_name").alias("source_file"), F.current_timestamp().alias("loaded_at"))
    .writeStream
    .option("checkpointLocation", checkpoint)
    .trigger(availableNow=True)  # load what is waiting, then stop
    .toTable(f"{catalog}.bank_bronze.transactions")
    .awaitTermination()
)

# COMMAND ----------

for name in ["customers", "accounts", "merchants", "fraud_reports"]:
    spark.read.option("header", True).csv(f"{raw}/{name}.csv").write.mode("overwrite").saveAsTable(f"{catalog}.bank_bronze.{name}")

spark.read.option("multiLine", True).json(f"{raw}/manifest.json").write.mode("overwrite").saveAsTable(f"{catalog}.bank_bronze.manifest")
