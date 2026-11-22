from flask import Blueprint, jsonify
from db import get_connection

schedule_bp = Blueprint("schedule", __name__)

@schedule_bp.route("/schedule/<int:student_id>")
def get_schedule(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT course_code, day_of_week, start_time, end_time, building
        FROM schedule
        WHERE student_id = %s;
    """, (student_id,))
    rows = cur.fetchall()
    conn.close()

    result = []
    for row in rows:
        result.append({
            "course_code": row[0],
            "day_of_week": row[1],
            "start_time": row[2],
            "end_time": row[3],
            "building": row[4],
        })
    return jsonify(result)
