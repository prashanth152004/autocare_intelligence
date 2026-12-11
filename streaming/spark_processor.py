"""
AutoCare Intelligence — PySpark Bronze -> Silver -> Gold Batch Processor.

Runs inside Spark/Airflow containers (or locally when pyspark is installed).
Performs schema enforcement, window-based deduplication, sensor bounds
sanitization, vehicle-level health aggregations, and Parquet/PostgreSQL output.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger("autocare.spark")


def run_spark_etl(
    bronze_path: str = "data/bronze/telemetry",
    silver_out: str = "data/silver/telemetry_parquet",
    gold_out: str = "data/gold/vehicle_telemetry_metrics",
) -> dict:
    try:
        from pyspark.sql import SparkSession, Window
        from pyspark.sql import functions as F
        from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType
    except ImportError:
        logger.warning("PySpark not installed in current venv; falling back to Pandas Silver processor.")
        import pandas as pd
        from streaming.lakehouse import cleanse_telemetry_df

        bronze_files = list(Path(bronze_path).rglob("*.jsonl"))
        if not bronze_files:
            return {"mode": "pandas_fallback", "processed": 0}
        frames = [pd.read_json(f, lines=True) for f in bronze_files]
        raw_df = pd.concat(frames, ignore_index=True)
        clean_df, rej_df = cleanse_telemetry_df(raw_df)
        Path(gold_out).mkdir(parents=True, exist_ok=True)
        agg = (
            clean_df.groupby("vehicle_id", as_index=False)
            .agg(
                event_count=("event_id", "count"),
                avg_temp=("temperature", "mean"),
                max_temp=("temperature", "max"),
                avg_rpm=("rpm", "mean"),
                avg_battery=("battery", "mean"),
                avg_vibration=("vibration", "mean"),
            )
        )
        agg.to_csv(Path(gold_out) / "vehicle_telemetry_metrics.csv", index=False)
        return {"mode": "pandas_fallback", "clean_rows": len(clean_df), "rejected_rows": len(rej_df), "vehicles": len(agg)}

    spark = (
        SparkSession.builder.appName("AutoCareIntelligence-BronzeSilverGold")
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )

    schema = StructType(
        [
            StructField("event_id", StringType(), False),
            StructField("vehicle_id", StringType(), False),
            StructField("timestamp", StringType(), False),
            StructField("rpm", IntegerType(), True),
            StructField("temperature", DoubleType(), True),
            StructField("battery", DoubleType(), True),
            StructField("vibration", DoubleType(), True),
            StructField("_ingestion_ts", StringType(), True),
        ]
    )

    raw_df = spark.read.schema(schema).json(f"{bronze_path}/*/*.jsonl")
    dedup_win = Window.partitionBy("event_id").orderBy(F.col("_ingestion_ts").asc())

    silver_df = (
        raw_df.filter(F.col("event_id").isNotNull() & F.col("vehicle_id").isNotNull())
        .withColumn("event_timestamp", F.to_timestamp("timestamp"))
        .filter(F.col("event_timestamp").isNotNull())
        .filter(F.col("rpm").between(0, 9000))
        .filter(F.col("temperature").between(-40.0, 160.0))
        .filter(F.col("battery").between(0.0, 20.0))
        .filter(F.col("vibration").between(0.0, 10.0))
        .withColumn("_rn", F.row_number().over(dedup_win))
        .filter(F.col("_rn") == 1)
        .drop("_rn")
        .withColumn("_silver_processed_at", F.current_timestamp())
    )

    silver_df.write.mode("overwrite").parquet(silver_out)

    gold_df = silver_df.groupBy("vehicle_id").agg(
        F.count("event_id").alias("event_count"),
        F.round(F.avg("temperature"), 2).alias("avg_temp"),
        F.max("temperature").alias("max_temp"),
        F.round(F.avg("rpm"), 2).alias("avg_rpm"),
        F.round(F.avg("battery"), 2).alias("avg_battery"),
        F.round(F.avg("vibration"), 3).alias("avg_vibration"),
        F.max("event_timestamp").alias("latest_event_ts"),
    )
    gold_df.write.mode("overwrite").parquet(gold_out)

    counts = {"mode": "pyspark", "silver_rows": silver_df.count(), "gold_vehicles": gold_df.count()}
    spark.stop()
    return counts


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(run_spark_etl())
