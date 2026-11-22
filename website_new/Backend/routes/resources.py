from flask import Blueprint, jsonify
from db import get_connection
from flask_cors import CORS


resources = Blueprint('resources', __name__)
CORS(resources)


# @resources.route('/resources')
# def get_resources():
#     conn = get_connection()
#     cur = conn.cursor()

#     cur.execute("""
#         SELECT r.resource_id, r.resource_name, b.building_name, c.category_name
#         FROM campus_resources r
#         JOIN buildings b ON r.building_id = b.building_id
#         JOIN resource_categories c ON r.category_id = c.category_id;
#     """)

#     rows = cur.fetchall()
#     cur.close()
#     conn.close()

#     return jsonify([
#         {
#             "id": row[0],
#             "name": row[1],
#             "building": row[2],
#             "category": row[3]
#         }
#         for row in rows
#     ])

@resources.route("/resources")
def get_resources():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT r.resource_id, r.resource_name, rc.category_name, b.building_name AS building,
               b.lat, b.lng, wt.walk_minutes,
               oh.open_time, oh.close_time
        FROM campus_resources r
        JOIN buildings b ON r.building_id = b.building_id
		JOIN resource_categories rc ON r.category_id = rc.category_id
        LEFT JOIN walking_times wt ON wt.building_id = b.building_id
        LEFT JOIN operating_hours oh ON oh.resource_id = r.resource_id
    """)
    rows = cur.fetchall()
    result = []
    for row in rows:
        open_time = row[7].strftime("%H:%M") if row[7] else None
        close_time = row[8].strftime("%H:%M") if row[8] else None

        result.append({
            "id": row[0],
            "name": row[1],
            "category": row[2],
            "building": row[3],
            "lat": row[4],
            "lng": row[5],
            "walk_minutes": row[6],
            "open_time": open_time,
            "close_time": close_time,
        })

       
    return jsonify(result)

