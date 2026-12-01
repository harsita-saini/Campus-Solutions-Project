from datetime import datetime
from pathlib import Path
import sys

from flask import Flask, jsonify, render_template, request, send_from_directory


BACKEND_DIR = Path(__file__).resolve().parents[1] / "website_new" / "Backend"
sys.path.insert(0, str(BACKEND_DIR))

from db import get_connection  # noqa: E402


app = Flask(__name__)
FEATURE_DIR = Path(__file__).resolve().parents[1] / "website_new" / "Frontend"


def load_categories():
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT category_id, category_name
            FROM resource_categories
            ORDER BY category_name;
            """
        )
        return [
            {"category_id": row[0], "category_name": row[1]}
            for row in cur.fetchall()
        ]
    finally:
        cur.close()
        conn.close()


@app.route("/", methods=["GET", "POST"])
def index():
    categories = load_categories()
    results = []
    error_message = None
    selected_category = ""
    selected_day = ""
    selected_start = ""
    selected_end = ""

    if request.method == "POST":
        selected_category = request.form.get("category_id", "")
        selected_day = request.form.get("day_of_week", "")
        selected_start = request.form.get("start_time", "")
        selected_end = request.form.get("end_time", "")

        if bool(selected_start) != bool(selected_end):
            error_message = "Please enter both a start time and an end time."
        elif selected_start and selected_end:
            try:
                start = datetime.strptime(selected_start, "%H:%M").time()
                end = datetime.strptime(selected_end, "%H:%M").time()
                if start >= end:
                    raise ValueError
            except ValueError:
                error_message = "Please enter a valid time range."

    if not error_message:
        conn = get_connection()
        cur = conn.cursor()
        try:
            category_filter = (
                int(selected_category)
                if selected_category and selected_category != "uncategorized"
                else None
            )
            uncategorized_filter = selected_category == "uncategorized"
            day_filter = selected_day or None
            start_filter = (
                datetime.strptime(selected_start, "%H:%M").time()
                if selected_start else None
            )
            end_filter = (
                datetime.strptime(selected_end, "%H:%M").time()
                if selected_end else None
            )
            cur.execute(
                """
                SELECT r.resource_name,
                       COALESCE(c.category_name, 'Uncategorized'),
                       r.description,
                       COALESCE(b.building_name, 'Online / Campus-wide'),
                       r.room_number, r.appointment_required,
                       COALESCE(a.start_time, '00:00'::time),
                       COALESCE(a.end_time, '23:59'::time),
                       r.always_available, (a.resource_id IS NOT NULL), r.official_url
                FROM campus_resources r
                LEFT JOIN resource_categories c ON r.category_id = c.category_id
                LEFT JOIN buildings b ON r.building_id = b.building_id
                LEFT JOIN LATERAL (
                    SELECT a.resource_id, a.start_time, a.end_time
                    FROM availability_slots a
                    WHERE a.resource_id = r.resource_id
                      AND (%s IS NULL OR a.day_of_week = %s)
                      AND (%s IS NULL OR a.start_time <= %s)
                      AND (%s IS NULL OR a.end_time >= %s)
                    ORDER BY a.start_time
                    LIMIT 1
                ) a ON TRUE
                WHERE (%s IS NULL OR (%s AND r.category_id IS NULL)
                       OR r.category_id = %s)
                  AND ((%s IS NULL AND %s IS NULL AND %s IS NULL)
                       OR a.resource_id IS NOT NULL OR r.always_available)
                ORDER BY r.resource_name;
                """,
                (day_filter, day_filter, start_filter, start_filter,
                 end_filter, end_filter, category_filter, uncategorized_filter,
                 category_filter,
                 day_filter, start_filter, end_filter),
            )
            results = [
                {
                    "resource_name": row[0],
                    "category_name": row[1],
                    "description": row[2],
                    "building_name": row[3],
                    "room_number": row[4],
                    "appointment_required": row[5],
                    "start_time": row[6],
                    "end_time": row[7],
                    "always_available": row[8],
                    "has_schedule": row[9],
                    "official_url": row[10],
                }
                for row in cur.fetchall()
            ]
        finally:
            cur.close()
            conn.close()

    return render_template(
        "index.html",
        categories=categories,
        results=results,
        error_message=error_message,
        selected_category=selected_category,
        selected_day=selected_day,
        selected_start=selected_start,
        selected_end=selected_end,
    )


@app.get("/<page>.html")
def feature_page(page):
    allowed_pages = {
        "schedule",
        "preferences",
        "search",
        "submit_resource",
        "admin",
    }
    if page not in allowed_pages:
        return "Not found", 404
    return render_template(f"{page}.html")


@app.get("/schedule/<int:student_id>")
def schedule(student_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT course_code, day_of_week, start_time, end_time,
                   b.building_name
            FROM student_schedules s
            JOIN buildings b ON s.building_id = b.building_id
            WHERE s.student_id = %s
            ORDER BY start_time;
            """,
            (student_id,),
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    return jsonify(
        [
            {
                "course_code": row[0],
                "day_of_week": row[1],
                "start_time": row[2].strftime("%H:%M"),
                "end_time": row[3].strftime("%H:%M"),
                "building": row[4],
            }
            for row in rows
        ]
    )


@app.route("/preferences/<int:student_id>", methods=["GET", "POST"])
def preferences(student_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        if request.method == "GET":
            cur.execute(
                """
                SELECT noise_pref, amenities, accessibility
                FROM student_preferences
                WHERE student_id = %s;
                """,
                (student_id,),
            )
            row = cur.fetchone()
            return jsonify(
                {
                    "noise_pref": row[0],
                    "amenities": row[1],
                    "accessibility": row[2],
                }
                if row
                else {}
            )

        data = request.get_json(silent=True) or {}
        cur.execute(
            """
            INSERT INTO student_preferences
                (student_id, noise_pref, amenities, accessibility)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (student_id)
            DO UPDATE SET noise_pref = EXCLUDED.noise_pref,
                          amenities = EXCLUDED.amenities,
                          accessibility = EXCLUDED.accessibility;
            """,
            (
                student_id,
                data.get("noise_pref"),
                data.get("amenities"),
                data.get("accessibility"),
            ),
        )
        conn.commit()
        return jsonify({"status": "success"})
    finally:
        cur.close()
        conn.close()


@app.post("/search_resources")
def search_resources():
    data = request.get_json(silent=True) or {}
    start_text = data.get("start_time")
    end_text = data.get("end_time")
    category = data.get("category") or None
    noise_pref = data.get("noise_pref") or None
    max_walk = data.get("max_walk") or None
    day_of_week = data.get("day_of_week") or None

    if not start_text or not end_text:
        return jsonify({"error": "Start time and end time are required."}), 400

    try:
        start = datetime.strptime(start_text, "%H:%M").time()
        end = datetime.strptime(end_text, "%H:%M").time()
        max_walk_value = int(max_walk) if max_walk else None
    except ValueError:
        return jsonify({"error": "Please enter valid times and walking time."}), 400

    if start >= end:
        return jsonify({"error": "End time must be later than start time."}), 400

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT DISTINCT ON (r.resource_id)
                r.resource_id, r.resource_name, c.category_name,
                b.building_name, ss.noise_level, ss.outlet_count,
                wt.walk_minutes, a.start_time, a.end_time,
                r.always_available
            FROM campus_resources r
            LEFT JOIN resource_categories c ON r.category_id = c.category_id
            LEFT JOIN buildings b ON r.building_id = b.building_id
            LEFT JOIN study_space_details ss ON ss.resource_id = r.resource_id
            LEFT JOIN walking_times wt ON wt.building_id = r.building_id
            LEFT JOIN availability_slots a
                ON a.resource_id = r.resource_id
               AND (%s IS NULL OR a.day_of_week = %s)
               AND a.start_time <= %s
               AND a.end_time >= %s
            WHERE (%s IS NULL OR c.category_name = %s)
              AND (%s IS NULL OR wt.walk_minutes <= %s OR wt.walk_minutes IS NULL)
              AND (a.resource_id IS NOT NULL OR r.always_available)
            ORDER BY r.resource_id,
                     CASE WHEN ss.noise_level = %s THEN 0 ELSE 1 END,
                     a.start_time NULLS LAST;
            """,
            (
                day_of_week,
                day_of_week,
                start,
                end,
                category,
                category,
                max_walk_value,
                max_walk_value,
                noise_pref,
            ),
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    return jsonify(
        [
            {
                "resource_id": row[0],
                "name": row[1],
                "category": row[2] or "Uncategorized",
                "building": row[3] or "Online / Campus-wide",
                "noise_level": row[4],
                "outlets": row[5],
                "walk_minutes": row[6],
                "available_start": row[7].strftime("%H:%M") if row[7] else None,
                "available_end": row[8].strftime("%H:%M") if row[8] else None,
                "score": 100 if row[4] == noise_pref else 70,
            }
            for row in rows
        ]
    )


@app.post("/submit_resource")
def submit_resource():
    data = request.get_json(silent=True) or {}
    if not data.get("resource_name"):
        return jsonify({"error": "Resource name is required."}), 400

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO pending_resources
                (resource_name, category_id, building_id, room_number,
                 description, official_url, always_available)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """,
            (
                data["resource_name"],
                data.get("category_id") or None,
                data.get("building_id") or None,
                data.get("room_number"),
                data.get("description"),
                data.get("official_url") or None,
                bool(data.get("always_available")),
            ),
        )
        conn.commit()
        return jsonify({"message": "Submitted!"}), 201
    finally:
        cur.close()
        conn.close()


@app.get("/api/pending_resources")
def pending_resources():
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT p.pending_id, p.resource_name, c.category_name,
                   b.building_name, p.room_number, p.description,
                   p.submitted_at, p.official_url, p.always_available
            FROM pending_resources p
            LEFT JOIN resource_categories c ON p.category_id = c.category_id
            LEFT JOIN buildings b ON p.building_id = b.building_id
            WHERE p.status = 'pending'
            ORDER BY p.submitted_at DESC;
            """
        )
        rows = cur.fetchall()
    finally:
        cur.close()
        conn.close()

    return jsonify(
        [
            {
                "pending_id": row[0],
                "resource_name": row[1],
                "category": row[2] or "Uncategorized",
                "building": row[3] or "Online / Campus-wide",
                "room_number": row[4],
                "description": row[5],
                "submitted_at": row[6].strftime("%Y-%m-%d %H:%M"),
                "official_url": row[7],
                "always_available": row[8],
            }
            for row in rows
        ]
    )


@app.post("/api/pending_resources/<int:pending_id>/<action>")
def review_resource(pending_id, action):
    if action not in {"approve", "reject"}:
        return jsonify({"error": "Invalid review action."}), 400

    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            """
            SELECT resource_name, category_id, building_id, room_number,
                   description, official_url, always_available
            FROM pending_resources
            WHERE pending_id = %s AND status = 'pending'
            FOR UPDATE;
            """,
            (pending_id,),
        )
        row = cur.fetchone()
        if not row:
            return jsonify({"error": "Pending resource was not found."}), 404

        if action == "approve":
            cur.execute(
                """
                INSERT INTO campus_resources
                    (resource_name, category_id, building_id, room_number,
                     description, official_url, always_available)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (resource_name, building_id)
                DO UPDATE SET description = EXCLUDED.description
                RETURNING resource_id;
                """,
                row,
            )
            resource_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO availability_slots
                    (resource_id, day_of_week, start_time, end_time)
                SELECT %s, days.day_of_week, '08:00'::time, '17:00'::time
                FROM (VALUES ('Monday'), ('Tuesday'), ('Wednesday'),
                             ('Thursday'), ('Friday')) AS days(day_of_week)
                WHERE NOT EXISTS (
                    SELECT 1 FROM availability_slots a
                    WHERE a.resource_id = %s
                      AND a.day_of_week = days.day_of_week
                );
                """,
                (resource_id, resource_id),
            )
            status = "approved"
        else:
            status = "rejected"

        cur.execute(
            "UPDATE pending_resources SET status = %s WHERE pending_id = %s;",
            (status, pending_id),
        )
        conn.commit()
        return jsonify({"status": status})
    finally:
        cur.close()
        conn.close()


if __name__ == "__main__":
    app.run(debug=True)
