"""Run identical transformations through SQLite and a local Spark session."""
import json
from pathlib import Path
from pyspark.sql import SparkSession
from pipeline import transform


def verify(spark, rows):
    spark.createDataFrame(rows, "id STRING, site STRING, days INT, revision INT").createOrReplaceTempView("bronze")
    for sql in Path("transform.sql").read_text().split(";"):
        if sql.strip():
            spark.sql(sql.replace("CREATE TEMPORARY VIEW", "CREATE OR REPLACE TEMPORARY VIEW"))
    for table, expected in transform(rows).items():
        result = [r.asDict() for r in spark.table(table).orderBy("site" if table=="gold" else "status").collect()]
        if result != expected:
            raise ValueError(f"{table} differs between engines")


if __name__ == "__main__":
    spark = (SparkSession.builder.master("local[2]").appName("HospitalParity")
             .config("spark.sql.shuffle.partitions","2").getOrCreate())
    try:
        rows = json.loads(Path("batch.json").read_text())
        verify(spark,rows)
        verify(spark,rows + [dict(id="X", site="East", days=None, revision=1),
                             dict(id="Y", site="West", days=3, revision=1),
                             dict(id="Y", site="West", days=5, revision=1)])
    finally:
        spark.stop()
