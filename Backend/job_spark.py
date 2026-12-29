import os
import sys
from decimal import Decimal

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType, LongType, StringType, StructField, StructType
from client import ClientAPI


SCHEMA_VENTES = StructType(
    [
        StructField("id", LongType(), nullable=False),
        StructField("produit", StringType(), nullable=False),
        StructField("quantite", LongType(), nullable=False),
        StructField("prix", DecimalType(12, 2), nullable=False),
    ]
)


def main():
    spark = SparkSession.builder.appName("AnalyseVentes").master("local[*]").getOrCreate()
    try:
        ventes = ClientAPI().get("/api/data")
        lignes = [
            (
                int(vente["id"]),
                vente["produit"],
                int(vente["quantite"]),
                Decimal(str(vente["prix"])),
            )
            for vente in ventes
        ]
        df = spark.createDataFrame(lignes, schema=SCHEMA_VENTES)
        df = df.withColumn("montant", F.col("quantite") * F.col("prix"))

        print("Chiffre d'affaires par produit :")
        (df.groupBy("produit")
           .agg(F.sum("quantite").alias("quantite_vendue"),
                F.sum("montant").alias("chiffre_affaires"))
           .orderBy(F.desc("chiffre_affaires"))
           .show())

        total = df.agg(F.sum("montant").alias("total")).first()["total"]
        print("Chiffre d'affaires total :", total or Decimal("0.00"), "DA")
    finally:
        spark.stop()


if __name__ == "__main__":
    main()