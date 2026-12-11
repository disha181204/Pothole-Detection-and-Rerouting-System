import os
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import requests
import pandas as pd
import math



app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
from auth import register_user, login_user

# =====================================
# LOAD POTHOLE DATASET
# =====================================

CSV_PATH = "database/potholes.csv"

df = pd.read_csv(CSV_PATH)

# Select open Bengaluru pothole reports
bengaluru = df[
    (df["city"].astype(str).str.strip().str.lower() == "bengaluru") &
    (df["status"].astype(str).str.strip().str.lower() == "open")
].copy()

bengaluru["latitude"] = pd.to_numeric(
    bengaluru["latitude"], errors="coerce"
)

bengaluru["longitude"] = pd.to_numeric(
    bengaluru["longitude"], errors="coerce"
)

bengaluru = bengaluru.dropna(
    subset=["latitude", "longitude"]
)


# =====================================
# HOME PAGE
# =====================================


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not full_name or not email or len(password) < 8:
            return render_template(
                "register.html",
                error="Please enter valid details. Password must be at least 8 characters."
            )

        success, message = register_user(full_name, email, password)

        if success:
            user = login_user(email, password)
            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]

            return redirect(url_for("home"))

        return render_template("register.html", error=message)

    return render_template("register.html")
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = login_user(email, password)

        if user:
            session.clear()
            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["user_email"] = user["email"]

            return redirect(url_for("home"))

        return render_template(
            "login.html",
            error="Invalid email or password."
        )

    return render_template("login.html")
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))
# =====================================
# SEARCH LOCATION
# =====================================

@app.route("/geocode", methods=["POST"])
def geocode():

    data = request.get_json()
    location = data.get("location", "").strip()

    if not location:
        return jsonify({
            "error": "Please enter a location"
        }), 400

    url = "https://nominatim.openstreetmap.org/search"

    params = {
        "q": location,
        "format": "jsonv2",
        "limit": 1
    }

    headers = {
        "User-Agent": "PotholeDetectionStudentProject/1.0"
    }

    try:
        response = requests.get(
            url,
            params=params,
            headers=headers,
            timeout=15
        )

        response.raise_for_status()
        results = response.json()

        if not results:
            return jsonify({
                "error": "Location not found"
            }), 404

        return jsonify({
            "name": results[0]["display_name"],
            "latitude": float(results[0]["lat"]),
            "longitude": float(results[0]["lon"])
        })

    except requests.RequestException:
        return jsonify({
            "error": "Location search service is unavailable"
        }), 503


# =====================================
# CALCULATE ALTERNATIVE ROAD ROUTES
# =====================================

@app.route("/route", methods=["POST"])
def calculate_route():

    data = request.get_json()

    start = data.get("start")
    destination = data.get("destination")

    if not start or not destination:
        return jsonify({
            "error": "Both locations are required"
        }), 400

    try:
        start_lat = float(start["latitude"])
        start_lon = float(start["longitude"])

        end_lat = float(destination["latitude"])
        end_lon = float(destination["longitude"])

    except (KeyError, TypeError, ValueError):
        return jsonify({
            "error": "Invalid location coordinates"
        }), 400

    url = (
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{start_lon},{start_lat};{end_lon},{end_lat}"
    )

    # Request up to 3 alternative routes
    params = {
        "overview": "full",
        "geometries": "geojson",
        "alternatives": "3",
        "steps": "true"
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        result = response.json()

        if result.get("code") != "Ok" or not result.get("routes"):
            return jsonify({
                "error": "No road route found"
            }), 404

        routes = []

        for index, route in enumerate(result["routes"]):

            # Convert OSRM route steps into simple turn-by-turn instructions.
            navigation_steps = []

            for leg in route.get("legs", []):
                for step in leg.get("steps", []):
                    maneuver = step.get("maneuver", {})
                    maneuver_type = maneuver.get("type", "")
                    modifier = maneuver.get("modifier", "")
                    road_name = step.get("name") or "the road"
                    distance_metres = round(step.get("distance", 0))

                    if maneuver_type == "depart":
                        instruction = f"Start on {road_name}"
                    elif maneuver_type == "arrive":
                        instruction = "You have arrived at your destination"
                    elif maneuver_type == "turn":
                        instruction = f"Turn {modifier} onto {road_name}" if modifier else f"Turn onto {road_name}"
                    elif maneuver_type == "new name":
                        instruction = f"Continue onto {road_name}"
                    elif maneuver_type == "merge":
                        instruction = f"Merge {modifier} onto {road_name}" if modifier else f"Merge onto {road_name}"
                    elif maneuver_type == "fork":
                        instruction = f"Keep {modifier} at the fork" if modifier else "Keep to the indicated fork"
                    elif maneuver_type in ("roundabout", "rotary"):
                        exit_number = maneuver.get("exit")
                        instruction = f"At the roundabout, take exit {exit_number}" if exit_number else "Enter the roundabout and follow the route"
                    elif maneuver_type == "end of road":
                        instruction = f"At the end of the road, turn {modifier}" if modifier else "Continue at the end of the road"
                    elif maneuver_type in ("on ramp", "off ramp"):
                        instruction = f"Take the {maneuver_type} {modifier}" if modifier else f"Take the {maneuver_type}"
                    else:
                        instruction = f"Continue on {road_name}"

                    navigation_steps.append({
                        "instruction": instruction,
                        "distance_metres": distance_metres,
                        "duration_seconds": round(step.get("duration", 0)),
                        "road_name": road_name
                    })

            routes.append({
                "route_number": index + 1,
                "distance_km": round(route["distance"] / 1000, 2),
                "duration_minutes": round(route["duration"] / 60, 2),
                "geometry": route["geometry"],
                "navigation_steps": navigation_steps
            })

        return jsonify({
            "routes": routes,
            "total_routes": len(routes)
        })

    except requests.RequestException:
        return jsonify({
            "error": "Route service is currently unavailable"
        }), 503


# =====================================
# GET BENGALURU POTHOLE LOCATIONS
# =====================================

@app.route("/potholes", methods=["GET"])
def get_potholes():

    records = bengaluru[
        ["id", "latitude", "longitude", "severity", "area"]
    ].fillna("").to_dict(orient="records")

    return jsonify({
        "total_potholes": len(records),
        "potholes": records
    })


# =====================================
# CALCULATE DISTANCE BETWEEN GPS POINTS
# =====================================

def calculate_distance(lat1, lon1, lat2, lon2):

    earth_radius = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2 +
        math.cos(lat1) * math.cos(lat2) *
        math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


# =====================================
# DISTANCE FROM POTHOLE TO ROAD SEGMENT
# =====================================

def distance_to_segment(
    pothole_lat,
    pothole_lon,
    start_lat,
    start_lon,
    end_lat,
    end_lon
):

    earth_radius = 6371000

    reference_lat = math.radians(pothole_lat)

    start_x = (
        earth_radius *
        math.radians(start_lon - pothole_lon) *
        math.cos(reference_lat)
    )

    start_y = (
        earth_radius *
        math.radians(start_lat - pothole_lat)
    )

    end_x = (
        earth_radius *
        math.radians(end_lon - pothole_lon) *
        math.cos(reference_lat)
    )

    end_y = (
        earth_radius *
        math.radians(end_lat - pothole_lat)
    )

    segment_x = end_x - start_x
    segment_y = end_y - start_y

    segment_length_squared = (
        segment_x ** 2 + segment_y ** 2
    )

    if segment_length_squared == 0:

        return math.sqrt(
            start_x ** 2 + start_y ** 2
        )

    projection = -(
        start_x * segment_x +
        start_y * segment_y
    ) / segment_length_squared

    projection = max(0, min(1, projection))

    nearest_x = start_x + projection * segment_x
    nearest_y = start_y + projection * segment_y

    distance = math.sqrt(
        nearest_x ** 2 + nearest_y ** 2
    )

    return distance


# =====================================
# COUNT POTHOLES NEAR A ROUTE
# =====================================

@app.route("/count-route-potholes", methods=["POST"])
def count_route_potholes():

    data = request.get_json()

    if not data:
        return jsonify({
            "error": "Request data is missing"
        }), 400

    coordinates = data.get("coordinates", [])

    if not isinstance(coordinates, list) or len(coordinates) < 2:
        return jsonify({
            "error": "At least two route coordinates are required"
        }), 400

    try:

        route_points = [
            (float(point[1]), float(point[0]))
            for point in coordinates
        ]

    except (IndexError, TypeError, ValueError):
        return jsonify({
            "error": "Invalid route coordinates"
        }), 400

    nearby_potholes = []

    search_radius = 50

    # Check every pothole against every route segment
    for _, pothole in bengaluru.iterrows():

        pothole_lat = float(pothole["latitude"])
        pothole_lon = float(pothole["longitude"])

        minimum_distance = float("inf")

        for i in range(len(route_points) - 1):

            start_lat, start_lon = route_points[i]
            end_lat, end_lon = route_points[i + 1]

            distance = distance_to_segment(
                pothole_lat,
                pothole_lon,
                start_lat,
                start_lon,
                end_lat,
                end_lon
            )

            minimum_distance = min(
                minimum_distance,
                distance
            )

            if minimum_distance <= search_radius:
                break

        if minimum_distance <= search_radius:

            nearby_potholes.append({
                "id": str(pothole["id"]),
                "latitude": pothole_lat,
                "longitude": pothole_lon,
                "severity": str(pothole["severity"]),
                "area": str(pothole["area"])
            })

    return jsonify({
        "nearby_pothole_count": len(nearby_potholes),
        "nearby_potholes": nearby_potholes,
        "search_radius_metres": search_radius
    })


# =====================================
# RUN FLASK APPLICATION
# =====================================

if __name__ == "__main__":
    app.run(debug=True)
