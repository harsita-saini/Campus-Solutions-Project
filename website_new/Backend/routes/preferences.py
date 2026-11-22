from flask import Blueprint, jsonify, request
from db import get_connection

preferences_bp = Blueprint("preferences", __name__)

@preferences_bp.route("/preferences/<int:student_id>", methods=["GET"])
def get_preferences(student_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT noise_pref, amenities, accessibility
        FROM preferences
        WHERE student_id = %s;
    """, (student_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return jsonify({"noise_pref": None, "amenities": None, "accessibility": None})

    return jsonify({
        "noise_pref": row[0],
        "amenities": row[1],
        "accessibility": row[2],
    })

@preferences_bp.route("/preferences/<int:student_id>", methods=["POST"])
def set_preferences(student_id):
    data = request.get_json()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO preferences (student_id, noise_pref, amenities, accessibility)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (student_id)
        DO UPDATE SET noise_pref = EXCLUDED.noise_pref,
                      amenities = EXCLUDED.amenities,
                      accessibility = EXCLUDED.accessibility;
    """, (
        student_id,
        data.get("noise_pref"),
        data.get("amenities"),
        data.get("accessibility"),
    ))
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})
