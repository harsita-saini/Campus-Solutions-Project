from flask import Blueprint, request, jsonify
from db import get_connection
from flask_cors import CORS

submit = Blueprint('submit', __name__)
CORS(submit)

@submit.route('/submit_resource', methods=['POST'])
def submit_resource():
    data = request.json

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO pending_resources
        (resource_name, category_id, building_id, room_number, description, status, submitted_at)
        VALUES (%s, %s, %s, %s, %s, 'pending', NOW());
    """, (
        data['resource_name'],
        data['category_id'],
        data['building_id'],
        data['room_number'],
        data['description']
    ))

    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": "Submitted!"})
