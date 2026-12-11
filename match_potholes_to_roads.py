
import pandas as pd
import numpy as np
from scipy.spatial import cKDTree
import os

# Input files
ROADS_FILE = "database/bengaluru_roads.csv"
POTHOLES_FILE = "database/potholes.csv"

# Output file
OUTPUT_FILE = "database/potholes_with_roads.csv"

print("Loading road and pothole datasets...")

roads = pd.read_csv(ROADS_FILE)
potholes = pd.read_csv(POTHOLES_FILE)

# Keep roads suitable for motor vehicles
vehicle_types = [
    "motorway", "motorway_link",
    "trunk", "trunk_link",
    "primary", "primary_link",
    "secondary", "secondary_link",
    "tertiary", "tertiary_link",
    "unclassified", "residential",
    "living_street", "service"
]

roads = roads[roads["road_type"].isin(vehicle_types)].copy()

# Convert road coordinate strings into individual GPS points
road_points = []
road_names = []
road_ids = []
road_types = []

print("Preparing road coordinates...")

for _, road in roads.iterrows():
    if pd.isna(road["coordinates"]):
        continue

    for coordinate in str(road["coordinates"]).split(";"):
        try:
            lat, lon = map(float, coordinate.split(","))

            road_points.append([lat, lon])
            road_names.append(road["road_name"])
            road_ids.append(road["road_id"])
            road_types.append(road["road_type"])

        except (ValueError, TypeError):
            continue

road_points = np.array(road_points, dtype=float)

if len(road_points) == 0:
    raise ValueError("No valid vehicle road coordinates found.")

print("Total road GPS points:", len(road_points))

# Build spatial index
print("Building spatial index...")

tree = cKDTree(road_points)

# Prepare pothole coordinates
valid = potholes["latitude"].notna() & potholes["longitude"].notna()

result = potholes.copy()

result["nearest_road_id"] = None
result["nearest_road_name"] = None
result["nearest_road_type"] = None
result["distance_to_road_m"] = np.nan
result["road_match_status"] = "unmatched"

# Approximate metres-per-degree conversion.
# Query in latitude-adjusted coordinates.
valid_indices = result.index[valid]

pothole_points = result.loc[
    valid_indices, ["latitude", "longitude"]
].to_numpy(dtype=float)

mean_lat = np.radians(
    np.concatenate([road_points[:, 0], pothole_points[:, 0]]).mean()
)

scale = np.array([111320.0, 111320.0 * np.cos(mean_lat)])

scaled_roads = road_points * scale
scaled_potholes = pothole_points * scale

tree = cKDTree(scaled_roads)

print("Matching potholes to nearest road points...")

distances, indices = tree.query(scaled_potholes, k=1)

# Accept matches within 50 metres
MAX_DISTANCE_METRES = 50

for position, original_index in enumerate(valid_indices):
    road_position = indices[position]
    distance = distances[position]

    result.at[original_index, "distance_to_road_m"] = round(
        float(distance), 2
    )

    if distance <= MAX_DISTANCE_METRES:
        result.at[original_index, "nearest_road_id"] = road_ids[road_position]
        result.at[original_index, "nearest_road_name"] = road_names[road_position]
        result.at[original_index, "nearest_road_type"] = road_types[road_position]
        result.at[original_index, "road_match_status"] = "matched"

os.makedirs("database", exist_ok=True)

result.to_csv(OUTPUT_FILE, index=False)

matched = (result["road_match_status"] == "matched").sum()
unmatched = len(result) - matched

print("\nMatching completed!")
print("Total pothole records:", len(result))
print("Matched records:", matched)
print("Unmatched records:", unmatched)
print("Saved to:", OUTPUT_FILE)
