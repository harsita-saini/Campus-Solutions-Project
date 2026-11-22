from flask import Blueprint, jsonify, request
from db import get_connection

search_bp = Blueprint("search", __name__)

@search_bp.route("/search_resources", methods=["POST"])
def search_resources():
    data = request.get_json()

    start_time = data.get("start_time")
    end_time = data.get("end_time")
    category = data.get("category")
    max_walk = data.get("max_walk")
    noise_pref = data.get("noise_pref")
    amenities = data.get("amenities")

    conn = get_connection()
    cur = conn.cursor()

    # Simplified example: you can add scoring logic here
    cur.execute("""
        SELECT r.id,
               r.name,
               r.category,
               b.name AS building,
               b.lat,
               b.lng,
               wt.walk_minutes,
               oh.open_time,
               oh.close_time,
               r.noise_level,
               r.outlets
        FROM resources r
        JOIN buildings b ON r.building_id = b.id
        LEFT JOIN walking_times wt ON wt.building_id = b.id
        LEFT JOIN operating_hours oh ON oh.resource_id = r.id;
    """)
    rows = cur.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            "id": row[0],
            "name": row[1],
            "category": row[2],
            "building": row[3],
            "lat": row[4],
            "lng": row[5],
            "walk_minutes": row[6],
            "open_time": row[7],
            "close_time": row[8],
            "noise_level": row[9],
            "outlets": row[10],
            "score": 0.8,  # placeholder
        })

    return jsonify(results)
