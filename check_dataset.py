
import pandas as pd

# Load the pothole CSV dataset
file_path = "database/potholes.csv"

df = pd.read_csv(file_path)

# Display dataset information
print("\n===== DATASET INFORMATION =====")

print("Total pothole reports:", len(df))

print("\nAvailable columns:")
print(df.columns.tolist())

# Count reports by city
print("\n===== CITY-WISE REPORTS =====")
print(df["city"].value_counts())

# Filter Bengaluru records
bengaluru = df[
    df["city"].astype(str).str.strip().str.lower() == "bengaluru"
].copy()

print("\n===== BENGALURU REPORTS =====")
print("Total Bengaluru reports:", len(bengaluru))

# Count open and closed reports
print("\n===== STATUS =====")
print(bengaluru["status"].value_counts(dropna=False))

# Count severity
print("\n===== SEVERITY =====")
print(bengaluru["severity"].value_counts(dropna=False))

# Check GPS coordinates
bengaluru["latitude"] = pd.to_numeric(
    bengaluru["latitude"], errors="coerce"
)

bengaluru["longitude"] = pd.to_numeric(
    bengaluru["longitude"], errors="coerce"
)

valid_gps = bengaluru.dropna(
    subset=["latitude", "longitude"]
)

print("\n===== GPS INFORMATION =====")
print("Bengaluru records with GPS:", len(valid_gps))

print("\nFirst 5 Bengaluru records:")
print(
    valid_gps[
        ["city", "latitude", "longitude", "status", "severity"]
    ].head()
)
