
import pandas as pd
import numpy as np
import os

from shapely.geometry import LineString, Point
from shapely.strtree import STRtree
from pyproj import Transformer

ROADS_FILE = "database/bengaluru_roads.csv"
POTHOLES_FILE = "database/potholes.csv"
OUTPUT_FILE = "database/potholes_with_roads_improved.csv"

MAX_DISTANCE_METRES = 50

print("Loading datasets...")

roads = pd.read_csv(ROADS_FILE)
potholes = pd.read_csv(POTHOLES_FILE)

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

# Project GPS coordinates into metres.
transformer = Transformer.from_crs(
    "EPSG:4326",
    "EPSG:32643",
    always_xy=True
)

road_lines = []
road_metadata = []

print("Creating road line segments...")

for _, road in roads.iterrows():

    if pd.isna(road["coordinates"]):
        continue

    try:
        gps_points = [
            tuple(map(float, item.split(",")))
            for item in str(road["coordinates"]).split(";")
        ]

        projected_points = [
            transformer.transform(lon, lat)
            for lat, lon in gps_points
        ]

        if len(projected_points) < 2:
            continue

        line = LineString(projected_points)

        if line.is_empty or not line.is_valid:
            continue

        road_lines.append(line)

        road_metadata.append({
            "road_id": road["road_id"],
            "road_name": road["road_name"],
            "road_type": road["road_type"]
        })

    except (ValueError, TypeError):
        continue

if not road_lines:
    raise ValueError("No valid road lines were created.")

print("Road lines created:", len(road_lines))

# Build spatial index.
print("Building spatial index...")

tree = STRtree(road_lines)

# Prepare result columns.
result = potholes.copy()

result["nearest_road_id"] = None
result["nearest_road_name"] = None
result["nearest_road_type"] = None
result["distance_to_road_m"] = np.nan
result["road_match_status"] = "unmatched"

print("Matching potholes to actual road lines...")

valid = (
    potholes["latitude"].notna()
    & potholes["longitude"].notna()
)

for index, row in potholes.loc[valid].iterrows():

    lat = float(row["latitude"])
    lon = float(row["longitude"])

    x, y = transformer.transform(lon, lat)
    point = Point(x, y)

    # Search road lines within the maximum allowed distance.
    candidate_indices = tree.query(
        point.buffer(MAX_DISTANCE_METRES)
    )

    if len(candidate_indices) == 0:
        continue

    nearest_index = min(
        candidate_indices,
        key=lambda i: point.distance(road_lines[int(i)])
    )

    distance = point.distance(
        road_lines[int(nearest_index)]
    )

    result.at[index, "distance_to_road_m"] = round(
        distance, 2
    )

    if distance <= MAX_DISTANCE_METRES:

        metadata = road_metadata[int(nearest_index)]

        result.at[index, "nearest_road_id"] = metadata["road_id"]
        result.at[index, "nearest_road_name"] = metadata["road_name"]
        result.at[index, "nearest_road_type"] = metadata["road_type"]
        result.at[index, "road_match_status"] = "matched"

os.makedirs("database", exist_ok=True)

result.to_csv(OUTPUT_FILE, index=False)

matched = (
    result["road_match_status"] == "matched"
).sum()

print("\nImproved matching completed!")
print("Total potholes:", len(result))
print("Matched:", matched)
print("Unmatched:", len(result) - matched)
print("Saved to:", OUTPUT_FILE)
