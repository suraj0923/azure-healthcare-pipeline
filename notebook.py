# Databricks notebook source
# Import this file as a source notebook and supply a dedicated ADLS demo root.
dbutils.widgets.text("root", "")
root = dbutils.widgets.get("root").rstrip("/")
if not root.startswith("abfss://") or not root.endswith("/portfolio-demo"):
    raise ValueError("Use a dedicated ADLS /portfolio-demo location")

batch = (spark.read.schema("id STRING, site STRING, days INT, revision INT")
         .option("multiLine", True).json(root + "/input/batch.json"))
if not batch.take(1):
    raise ValueError("Empty batch")
batch.write.format("delta").mode("overwrite").save(root + "/bronze")
spark.read.format("delta").load(root + "/bronze").createOrReplaceTempView("bronze")
sql = dbutils.fs.head(root + "/input/transform.sql", 65536)
for statement in sql.split(";"):
    if statement.strip():
        spark.sql(statement.replace("CREATE TEMPORARY VIEW", "CREATE OR REPLACE TEMPORARY VIEW"))
for layer in ("silver", "exceptions", "gold"):
    spark.table(layer).write.format("delta").mode("overwrite").save(root + "/" + layer)
