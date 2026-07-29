import pandas as pd
import numpy as np
import re
import time

from sklearn.neighbors import BallTree

# =====================================================
# CONFIGURATION
# =====================================================

INPUT_FILE = r"C:\Users\CRISTO.CRISTO\OneDrive - Zurich APAC\Documents\Working Files\Data Polis up to Dec ZAI & ZGTI.xlsx"
OUTPUT_FILE = "Data Polis with SI Accumulation.xlsx"

RADIUS_METER = 50
EARTH_RADIUS_METER = 6371000

# =====================================================
# START TIMER
# =====================================================

start_time = time.time()

print("=" * 60)
print("STARTING PROCESS")
print("=" * 60)

# =====================================================
# LOAD EXCEL
# =====================================================

print("Loading Excel file...")

df = pd.read_excel(
    INPUT_FILE,
    engine="openpyxl"
)

print(f"Total records : {len(df):,}")

# =====================================================
# PARSE RISK COORDINATE
# =====================================================

def parse_coordinate(value):

    if pd.isna(value):
        return np.nan, np.nan

    try:

        txt = str(value).strip()

        txt = txt.replace(";", ",")
        txt = txt.replace("|", ",")
        txt = txt.replace("(", "")
        txt = txt.replace(")", "")

        numbers = re.findall(
            r'-?\d+\.\d+|-?\d+',
            txt
        )

        if len(numbers) < 2:
            return np.nan, np.nan

        lat = float(numbers[0])
        lon = float(numbers[1])

        if not (-90 <= lat <= 90):
            return np.nan, np.nan

        if not (-180 <= lon <= 180):
            return np.nan, np.nan

        return lat, lon

    except:
        return np.nan, np.nan


print("Parsing coordinates...")

coords = df["Object_Info_2"].apply(parse_coordinate)

df["lat"] = coords.str[0]
df["lon"] = coords.str[1]

# =====================================================
# FILTER VALID COORDINATES
# =====================================================

valid_mask = (
    df["lat"].notna()
    & df["lon"].notna()
)

valid_df = df.loc[valid_mask].copy()

print(f"Valid coordinates : {len(valid_df):,}")
print(f"Skipped records   : {len(df) - len(valid_df):,}")

if len(valid_df) == 0:
    raise Exception("No valid coordinates found.")

# =====================================================
# PREPARE COORDINATES FOR BALLTREE
# =====================================================

print("Preparing coordinates...")

coords_rad = np.radians(
    valid_df[["lat", "lon"]].to_numpy()
)

radius_rad = (
    RADIUS_METER
    / EARTH_RADIUS_METER
)

# =====================================================
# BUILD SPATIAL INDEX
# =====================================================

print("Building BallTree...")

tree = BallTree(
    coords_rad,
    metric="haversine"
)

# =====================================================
# SEARCH NEIGHBORS WITHIN 50 METERS
# =====================================================

print("Searching neighbors within 50 meters...")

neighbors = tree.query_radius(
    coords_rad,
    r=radius_rad
)

# =====================================================
# PREPARE SUM INSURED
# =====================================================

print("Preparing Sum Insured...")

sum_insured_array = (
    pd.to_numeric(
        valid_df["Sum_Insured_Gross_Full"],
        errors="coerce"
    )
    .fillna(0)
    .to_numpy()
)

# =====================================================
# CALCULATE SI ACCUMULATION
#
# LOGIC:
#
# A-B <= 50m
# B-C <= 50m
# A-C > 50m
#
# RESULT:
# A = A+B
# B = A+B+C
# C = B+C
# =====================================================

print("Calculating SI Accumulation...")

accumulations = np.fromiter(
    (
        sum_insured_array[idx].sum()
        for idx in neighbors
    ),
    dtype=np.float64,
    count=len(neighbors)
)

valid_df["SI Accumulation"] = accumulations

# =====================================================
# WRITE RESULT BACK
# =====================================================

print("Writing result back to dataframe...")

df["SI Accumulation"] = np.nan

df.loc[
    valid_df.index,
    "SI Accumulation"
] = valid_df["SI Accumulation"]

# =====================================================
# CLEAN TEMP COLUMNS
# =====================================================

df.drop(
    columns=[
        "lat",
        "lon"
    ],
    inplace=True,
    errors="ignore"
)

# =====================================================
# SAVE OUTPUT
# =====================================================

print("Saving output file...")

df.to_excel(
    OUTPUT_FILE,
    index=False
)

# =====================================================
# SUMMARY
# =====================================================

elapsed_time = round(
    time.time() - start_time,
    2
)

print("=" * 60)
print("PROCESS COMPLETED")
print("=" * 60)
print(f"Total Records     : {len(df):,}")
print(f"Valid Coordinates : {len(valid_df):,}")
print(f"Output File       : {OUTPUT_FILE}")
print(f"Execution Time    : {elapsed_time} seconds")
print("=" * 60)