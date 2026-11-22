from flask import Flask, request, jsonify
from flask_cors import CORS
from routes.resources import resources
from routes.submit import submit
from db import get_connection

app = Flask(__name__)

app.register_blueprint(resources)
app.register_blueprint(submit)

CORS(app, resources={r"/*": {"origins": "*"}})

@app.route("/schedule/<int:student_id>")
def get_schedule(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT course_code, day_of_week, start_time, end_time, b.building_name
        FROM student_schedules s
        JOIN buildings b ON s.building_id = b.building_id
        WHERE s.student_id = %s
        ORDER BY day_of_week, start_time;
    """, (student_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return jsonify([
        {
            "course_code": r[0],
            "day_of_week": r[1],
            "start_time": r[2].strftime("%H:%M"),
            "end_time": r[3].strftime("%H:%M"),
            "building": r[4]
        }
        for r in rows
    ])

@app.route("/preferences/<int:student_id>", methods=["GET", "POST"])
def preferences(student_id):
    conn = get_connection()
    cur = conn.cursor()

    if request.method == "GET":
        cur.execute("""
            SELECT noise_pref, amenities, accessibility
            FROM student_preferences
            WHERE student_id = %s;
        """, (student_id,))
        row = cur.fetchone()
        cur.close()
        conn.close()

        if row:
            return jsonify({
                "noise_pref": row[0],
                "amenities": row[1],
                "accessibility": row[2]
            })
        return jsonify({})

    data = request.get_json()
    cur.execute("""
        INSERT INTO student_preferences (student_id, noise_pref, amenities, accessibility)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (student_id)
        DO UPDATE SET noise_pref = EXCLUDED.noise_pref,
                      amenities = EXCLUDED.amenities,
                      accessibility = EXCLUDED.accessibility;
    """, (student_id, data["noise_pref"], data["amenities"], data["accessibility"]))
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"status": "success"})

@app.route("/search_resources", methods=["POST"])
def search_resources():
    params = request.get_json()

    start = params["start_time"]
    end = params["end_time"]
    category = params["category"]
    max_walk = params["max_walk"]
    noise_pref = params["noise_pref"]
    amenities = params["amenities"]

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT 
            r.resource_id,
            r.resource_name,
            b.building_name,
            c.category_name,
            ss.noise_level,
            ss.outlet_count,
            wt.walk_minutes,
            a.start_time,
            a.end_time
        FROM campus_resources r
        JOIN buildings b ON r.building_id = b.building_id
        JOIN resource_categories c ON r.category_id = c.category_id
        LEFT JOIN study_space_details ss ON ss.resource_id = r.resource_id
        LEFT JOIN walking_times wt ON wt.resource_id = r.resource_id
        LEFT JOIN availability_slots a ON a.resource_id = r.resource_id
        WHERE (%s IS NULL OR c.category_name = %s)
          AND (%s IS NULL OR ss.noise_level = %s)
          AND (%s IS NULL OR wt.walk_minutes <= %s)
          AND (a.start_time <= %s AND a.end_time >= %s)
    """, (category, category, noise_pref, noise_pref, max_walk, max_walk, start, end))

    rows = cur.fetchall()
    cur.close()
    conn.close()

    results = []
    for r in rows:
        score = 0

        # Ranking logic
        if r[3] == category:
            score += 20
        if r[4] == noise_pref:
            score += 20
        if r[6] <= int(max_walk):
            score += 20
        if r[7] <= start and r[8] >= end:
            score += 40

        results.append({
            "resource_id": r[0],
            "name": r[1],
            "building": r[2],
            "category": r[3],
            "noise_level": r[4],
            "outlets": r[5],
            "walk_minutes": r[6],
            "available_start": str(r[7]),
            "available_end": str(r[8]),
            "score": score
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    return jsonify(results)


if __name__ == "__main__":
    app.run(debug=True)
