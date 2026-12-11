
import osmium
import csv
import os

PBF_FILE = os.path.join(
    "osm_data",
    "planet_77.457,12.797_77.888,13.082.osm.pbf"
)

OUTPUT_FILE = os.path.join("database", "bengaluru_roads.csv")

class RoadHandler(osmium.SimpleHandler):

    def __init__(self):
        super().__init__()
        self.roads = []

    def way(self, w):
        highway = w.tags.get("highway")

        if not highway:
            return

        coordinates = []

        for node in w.nodes:
            if node.location.valid():
                coordinates.append(
                    (node.location.lat, node.location.lon)
                )

        if len(coordinates) < 2:
            return

        self.roads.append({
            "road_id": w.id,
            "road_name": w.tags.get("name", "Unnamed Road"),
            "road_type": highway,
            "coordinates": ";".join(
                f"{lat},{lon}" for lat, lon in coordinates
            )
        })


if not os.path.exists(PBF_FILE):
    raise FileNotFoundError(f"PBF file not found: {PBF_FILE}")

handler = RoadHandler()

print("Reading Bengaluru OSM file...")
handler.apply_file(PBF_FILE, locations=True)

os.makedirs("database", exist_ok=True)

with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=[
            "road_id",
            "road_name",
            "road_type",
            "coordinates"
        ]
    )

    writer.writeheader()
    writer.writerows(handler.roads)

print("\nRoad extraction completed!")
print("Total roads extracted:", len(handler.roads))
print("Saved to:", OUTPUT_FILE)
