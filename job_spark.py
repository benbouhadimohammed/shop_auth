import os
import sys

os.environ["PYSPARK_PYTHON"] = sys.executable
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from client import ClientAPI

spark = SparkSession.builder.appName("AnalyseVentes").master("local[*]").getOrCreate()

commandes = ClientAPI().get("/api/data")
df = spark.createDataFrame(commandes)
df = df.withColumn("montant", F.col("quantite") * F.col("prix"))

print("Chiffre d'affaires par produit :")
(df.groupBy("produit")
   .agg(F.sum("quantite").alias("quantite_vendue"),
        F.sum("montant").alias("chiffre_affaires"))
   .orderBy(F.desc("chiffre_affaires"))
   .show())

print("Chiffre d'affaires total :", df.agg(F.sum("montant")).first()[0], "DA")
spark.stop()