# Databricks notebook source
# Separate, single-writer incremental demo. Keep input files immutable.
from delta.tables import DeltaTable
from pyspark.sql import Window, functions as F

dbutils.widgets.text("root", "")
root = dbutils.widgets.get("root").rstrip("/")
if not root.startswith("abfss://") or not root.endswith("/portfolio-demo"):
    raise ValueError("Provide a dedicated demo directory")
target = root + "/latest"
incoming = (spark.read.schema("id STRING, site STRING, days INT, revision INT")
            .option("multiLine", True).json(root + "/changes/*.json").distinct())
invalid = incoming.where("""id IS NULL OR trim(id)='' OR site IS NULL OR trim(site)=''
    OR days IS NULL OR days NOT BETWEEN 1 AND 14 OR revision IS NULL OR revision < 1""")
if not incoming.take(1) or invalid.take(1):
    raise ValueError("Empty or malformed batch")
if incoming.groupBy("id", "revision").count().where("count > 1").take(1):
    raise ValueError("Conflicting source versions")
order = Window.partitionBy("id").orderBy(F.desc("revision"))
latest = incoming.withColumn("rn", F.row_number().over(order)).where("rn=1").drop("rn")
if not DeltaTable.isDeltaTable(spark, target):
    latest.write.format("delta").mode("errorifexists").save(target)
else:
    current = DeltaTable.forPath(spark, target)
    conflicts = (latest.alias("s").join(current.toDF().alias("t"), ["id", "revision"])
                 .where("s.days <> t.days OR s.site <> t.site"))
    if conflicts.take(1):
        raise ValueError("Conflicting current revision")
    (current.alias("t").merge(latest.alias("s"), "s.id = t.id")
     .whenMatchedUpdateAll(condition="s.revision > t.revision")
     .whenNotMatchedInsertAll().execute())
