from contextlib import contextmanager
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from zoneinfo import ZoneInfo
import hashlib
import hmac
import math
import os
import sys

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)


BACKEND_DIR = Path(__file__).resolve().parents[1] / "website_new" / "Backend"
sys.path.insert(0, str(BACKEND_DIR))

from db import get_connection  # noqa: E402


app = Flask(__name__)
FEATURE_DIR = Path(__file__).resolve().parents[1] / "website_new" / "Frontend"

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

CAMPUS_TZ = ZoneInfo("America/Los_Angeles")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DAY_ABBR = {day: day[:3] for day in DAYS}
NOISE_LEVELS = ["Quiet", "Moderate", "Collaborative"]
DEMO_STUDENT_ID = 1

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
_secret = os.getenv("SECRET_KEY")
if not _secret:
    # Stable across gunicorn workers so admin logins keep working.
    # Setting SECRET_KEY explicitly is still recommended.
    _secret = hashlib.sha256(
        ("campus-solutions:" + (ADMIN_PASSWORD or "local-dev")).encode()
    ).hexdigest()
app.config.update(
    SECRET_KEY=_secret,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

# Average walking speed (metres per minute) and a detour factor because
# campus paths are never a straight line.
WALK_METERS_PER_MIN = 80
WALK_DETOUR_FACTOR = 1.3

MAX_LEN = {
    "resource_name": 150,
    "room_number": 30,
    "description": 1000,
    "official_url": 500,
    "course_code": 20,
    "amenities": 200,
    "accessibility": 200,
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

@contextmanager
def db_cursor():
    conn = get_connection()
    cur = conn.cursor()
    try:
        yield conn, cur
    finally:
        cur.close()
        conn.close()


def now_local():
    return datetime.now(CAMPUS_TZ)


def parse_time(text):
    """Parse 'HH:MM' (or 'HH:MM:SS') into a time. Returns None for blanks."""
    if not text:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue
    raise ValueError(f"Invalid time: {text}")


def format_time(value):
    if value is None:
        return ""
    return value.strftime("%I:%M %p").lstrip("0")


def clean_text(value, field):
    """Trim a text field and enforce its maximum length."""
    if value is None:
        return None
    value = str(value).strip()
    if not value:
        return None
    limit = MAX_LEN.get(field)
    if limit and len(value) > limit:
        raise ValueError(f"{field.replace('_', ' ').capitalize()} must be "
                         f"{limit} characters or fewer.")
    return value


def safe_url(value):
    """Only allow plain http(s) links so stored URLs cannot run scripts."""
    if not value:
        return None
    value = value.strip()
    if value.lower().startswith(("http://", "https://")) and " " not in value:
        return value
    return None


def walk_minutes_between(origin, destination):
    """Estimated walking minutes between two buildings using lat/lng."""
    if not origin or not destination:
        return None
    if origin.get("building_id") == destination.get("building_id"):
        return 0
    lat1, lng1 = origin.get("lat"), origin.get("lng")
    lat2, lng2 = destination.get("lat"), destination.get("lng")
    if None in (lat1, lng1, lat2, lng2):
        return None
    radius = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    meters = 2 * radius * math.asin(math.sqrt(a)) * WALK_DETOUR_FACTOR
    return max(1, round(meters / WALK_METERS_PER_MIN))


def load_categories():
    with db_cursor() as (_, cur):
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


def load_buildings():
    with db_cursor() as (_, cur):
        cur.execute(
            """
            SELECT building_id, building_name, lat, lng
            FROM buildings
            ORDER BY building_name;
            """
        )
        return [
            {"building_id": row[0], "building_name": row[1],
             "lat": row[2], "lng": row[3]}
            for row in cur.fetchall()
        ]


def load_hours(cur, resource_ids):
    """Return {resource_id: [(day, start, end), ...]} for the given ids."""
    hours = {resource_id: [] for resource_id in resource_ids}
    if not resource_ids:
        return hours
    cur.execute(
        """
        SELECT resource_id, day_of_week, start_time, end_time
        FROM availability_slots
        WHERE resource_id = ANY(%s)
        ORDER BY resource_id, start_time;
        """,
        (list(resource_ids),),
    )
    for resource_id, day, start, end in cur.fetchall():
        hours[resource_id].append((day, start, end))
    return hours


def summarize_hours(slots):
    """Group days that share the same hours, e.g. 'Mon–Fri: 8:00 AM – 5:00 PM'."""
    by_day = {}
    for day, start, end in slots:
        by_day.setdefault(day, []).append(f"{format_time(start)} – {format_time(end)}")

    groups = []
    for day in DAYS:
        if day not in by_day:
            continue
        label = ", ".join(by_day[day])
        if (groups and groups[-1]["label"] == label
                and DAYS.index(groups[-1]["last"]) == DAYS.index(day) - 1):
            groups[-1]["last"] = day
        else:
            groups.append({"first": day, "last": day, "label": label})

    lines = []
    for group in groups:
        if group["first"] == group["last"]:
            days = DAY_ABBR[group["first"]]
        else:
            days = f"{DAY_ABBR[group['first']]}–{DAY_ABBR[group['last']]}"
        lines.append({"days": days, "hours": group["label"]})
    return lines


def open_status(slots, always_available, moment=None):
    """Describe whether a resource is open right now."""
    if always_available:
        return {"state": "open", "label": "Always available"}
    if not slots:
        return {"state": "unknown", "label": "Hours not listed"}

    moment = moment or now_local()
    today = moment.strftime("%A")
    current = moment.time().replace(second=0, microsecond=0)
    today_slots = sorted((s, e) for d, s, e in slots if d == today)

    for start, end in today_slots:
        if start <= current < end:
            return {"state": "open", "label": f"Open now · until {format_time(end)}"}
    for start, _ in today_slots:
        if current < start:
            return {"state": "later", "label": f"Opens today at {format_time(start)}"}
    return {"state": "closed", "label": "Closed now"}


def is_admin():
    return bool(session.get("is_admin"))


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return jsonify({"error": "Please sign in as an admin."}), 401
        return view(*args, **kwargs)
    return wrapper


@app.context_processor
def inject_globals():
    return {
        "current_path": request.path,
        "days": DAYS,
        "noise_levels": NOISE_LEVELS,
        "is_admin": is_admin(),
        "current_year": now_local().year,
    }


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith(("/api/", "/schedule/", "/preferences/",
                                 "/search_resources", "/submit_resource")):
        return jsonify({"error": "Not found."}), 404
    return render_template("error.html", code=404,
                           title="Page not found",
                           message="We could not find that page."), 404


@app.errorhandler(500)
def server_error(_error):
    if request.path.startswith(("/api/", "/schedule/", "/preferences/",
                                 "/search_resources", "/submit_resource")):
        return jsonify({"error": "Something went wrong on our side. "
                                 "Please try again."}), 500
    return render_template("error.html", code=500,
                           title="Something went wrong",
                           message="Please try again in a moment."), 500


@app.get("/healthz")
def healthz():
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Find Resources (home page)
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET", "POST"])
def index():
    categories = load_categories()
    results = []
    error_message = None

    values = request.values
    selected_query = (values.get("q") or "").strip()[:100]
    selected_category = values.get("category_id", "")
    selected_day = values.get("day_of_week", "")
    selected_start = values.get("start_time", "")
    selected_end = values.get("end_time", "")
    selected_open_now = values.get("open_now") in {"1", "on", "true"}

    category_ids = {str(category["category_id"]) for category in categories}
    start = end = None

    if selected_category and selected_category != "uncategorized" \
            and selected_category not in category_ids:
        error_message = "Please choose a category from the list."
    elif selected_day and selected_day not in DAYS:
        error_message = "Please choose a day from the list."
    elif bool(selected_start) != bool(selected_end):
        error_message = "Please enter both a start time and an end time."
    elif selected_start and selected_end:
        try:
            start = parse_time(selected_start)
            end = parse_time(selected_end)
            if start >= end:
                raise ValueError
        except ValueError:
            error_message = "Please enter a valid time range (end after start)."

    if not error_message:
        category_filter = (
            int(selected_category)
            if selected_category and selected_category != "uncategorized"
            else None
        )
        params = {
            "category": category_filter,
            "uncategorized": selected_category == "uncategorized",
            "day": selected_day or None,
            "start": start,
            "end": end,
            "query": selected_query or None,
            "like": f"%{selected_query}%",
        }
        with db_cursor() as (_, cur):
            cur.execute(
                """
                SELECT r.resource_id,
                       r.resource_name,
                       COALESCE(c.category_name, 'Uncategorized'),
                       r.description,
                       COALESCE(b.building_name, 'Online / Campus-wide'),
                       r.room_number, r.appointment_required,
                       r.always_available, r.official_url,
                       a.start_time, a.end_time
                FROM campus_resources r
                LEFT JOIN resource_categories c ON r.category_id = c.category_id
                LEFT JOIN buildings b ON r.building_id = b.building_id
                LEFT JOIN LATERAL (
                    SELECT a.start_time, a.end_time
                    FROM availability_slots a
                    WHERE a.resource_id = r.resource_id
                      AND (%(day)s::text IS NULL OR a.day_of_week = %(day)s)
                      AND (%(start)s::time IS NULL OR a.start_time <= %(start)s)
                      AND (%(end)s::time IS NULL OR a.end_time >= %(end)s)
                    ORDER BY a.start_time
                    LIMIT 1
                ) a ON TRUE
                WHERE (
                        (%(category)s::int IS NULL AND NOT %(uncategorized)s)
                        OR (%(uncategorized)s AND r.category_id IS NULL)
                        OR r.category_id = %(category)s
                      )
                  AND (
                        %(query)s::text IS NULL
                        OR r.resource_name ILIKE %(like)s
                        OR r.description ILIKE %(like)s
                        OR c.category_name ILIKE %(like)s
                        OR b.building_name ILIKE %(like)s
                      )
                  AND (
                        (%(day)s::text IS NULL AND %(start)s::time IS NULL)
                        OR a.start_time IS NOT NULL
                        OR r.always_available
                      )
                ORDER BY LOWER(r.resource_name);
                """,
                params,
            )
            rows = cur.fetchall()
            hours = load_hours(cur, [row[0] for row in rows])

        moment = now_local()
        for row in rows:
            slots = hours.get(row[0], [])
            status = open_status(slots, row[7], moment)
            if selected_open_now and status["state"] != "open":
                continue
            results.append(
                {
                    "resource_id": row[0],
                    "resource_name": row[1],
                    "category_name": row[2],
                    "description": row[3],
                    "building_name": row[4],
                    "room_number": row[5],
                    "appointment_required": row[6],
                    "always_available": row[7],
                    "official_url": safe_url(row[8]),
                    "match_start": format_time(row[9]) if row[9] else None,
                    "match_end": format_time(row[10]) if row[10] else None,
                    "has_schedule": bool(slots),
                    "weekly_hours": summarize_hours(slots),
                    "status": status,
                }
            )

    filters_active = any([selected_query, selected_category, selected_day,
                          selected_start, selected_end, selected_open_now])
    open_count = sum(1 for r in results if r["status"]["state"] == "open")

    return render_template(
        "index.html",
        categories=categories,
        results=results,
        error_message=error_message,
        filters_active=filters_active,
        open_count=open_count,
        today=now_local().strftime("%A"),
        selected_query=selected_query,
        selected_category=selected_category,
        selected_day=selected_day,
        selected_start=selected_start,
        selected_end=selected_end,
        selected_open_now=selected_open_now,
    )


# ---------------------------------------------------------------------------
# Feature pages
# ---------------------------------------------------------------------------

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
        abort(404)

    if page == "admin":
        if not is_admin():
            return redirect(url_for("admin_login"))
        return render_template("admin.html", categories=load_categories(),
                               buildings=load_buildings())

    context = {}
    if page in {"schedule", "search", "submit_resource"}:
        context["buildings"] = load_buildings()
    if page in {"search", "submit_resource"}:
        context["categories"] = load_categories()
    return render_template(f"{page}.html", **context)


# ---------------------------------------------------------------------------
# Schedule
# ---------------------------------------------------------------------------

def day_order_sql(column):
    return ("CASE " + column + " "
            + " ".join(f"WHEN '{day}' THEN {i}" for i, day in enumerate(DAYS))
            + " ELSE 99 END")


@app.get("/schedule/<int:student_id>")
def schedule(student_id):
    with db_cursor() as (_, cur):
        cur.execute(
            f"""
            SELECT s.course_code, s.day_of_week, s.start_time, s.end_time,
                   b.building_name, s.schedule_id, s.building_id
            FROM student_schedules s
            JOIN buildings b ON s.building_id = b.building_id
            WHERE s.student_id = %s
            ORDER BY {day_order_sql('s.day_of_week')}, s.start_time;
            """,
            (student_id,),
        )
        rows = cur.fetchall()

    return jsonify(
        [
            {
                "course_code": row[0],
                "day_of_week": row[1],
                "start_time": row[2].strftime("%H:%M"),
                "end_time": row[3].strftime("%H:%M"),
                "building": row[4],
                "schedule_id": row[5],
                "building_id": row[6],
            }
            for row in rows
        ]
    )


@app.post("/schedule/<int:student_id>")
def add_schedule_item(student_id):
    data = request.get_json(silent=True) or {}
    try:
        course_code = clean_text(data.get("course_code"), "course_code")
        day = data.get("day_of_week")
        start = parse_time(data.get("start_time"))
        end = parse_time(data.get("end_time"))
        building_id = int(data.get("building_id") or 0)
    except (ValueError, TypeError) as error:
        message = str(error) if "characters" in str(error) else \
            "Please check the class details."
        return jsonify({"error": message}), 400

    if not course_code:
        return jsonify({"error": "Please enter a course code."}), 400
    if day not in DAYS:
        return jsonify({"error": "Please choose a day."}), 400
    if not start or not end or start >= end:
        return jsonify({"error": "End time must be later than start time."}), 400

    with db_cursor() as (conn, cur):
        cur.execute("SELECT 1 FROM buildings WHERE building_id = %s;", (building_id,))
        if not cur.fetchone():
            return jsonify({"error": "Please choose a building."}), 400
        cur.execute("SELECT 1 FROM students WHERE student_id = %s;", (student_id,))
        if not cur.fetchone():
            return jsonify({"error": "Student was not found."}), 404
        cur.execute(
            """
            SELECT course_code FROM student_schedules
            WHERE student_id = %s AND day_of_week = %s
              AND start_time < %s AND end_time > %s
            LIMIT 1;
            """,
            (student_id, day, end, start),
        )
        clash = cur.fetchone()
        if clash:
            return jsonify({"error": f"That time overlaps with {clash[0]} on {day}."}), 409
        cur.execute(
            """
            INSERT INTO student_schedules
                (student_id, course_code, day_of_week, start_time, end_time, building_id)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING schedule_id;
            """,
            (student_id, course_code.upper(), day, start, end, building_id),
        )
        schedule_id = cur.fetchone()[0]
        conn.commit()
    return jsonify({"status": "success", "schedule_id": schedule_id}), 201


@app.delete("/schedule/<int:student_id>/<int:schedule_id>")
def delete_schedule_item(student_id, schedule_id):
    with db_cursor() as (conn, cur):
        cur.execute(
            "DELETE FROM student_schedules WHERE student_id = %s AND schedule_id = %s;",
            (student_id, schedule_id),
        )
        deleted = cur.rowcount
        conn.commit()
    if not deleted:
        return jsonify({"error": "Class was not found."}), 404
    return jsonify({"status": "deleted"})


# ---------------------------------------------------------------------------
# Preferences
# ---------------------------------------------------------------------------

def load_preferences(cur, student_id):
    cur.execute(
        """
        SELECT noise_pref, amenities, accessibility
        FROM student_preferences
        WHERE student_id = %s;
        """,
        (student_id,),
    )
    row = cur.fetchone()
    if not row:
        return {}
    return {"noise_pref": row[0], "amenities": row[1], "accessibility": row[2]}


@app.route("/preferences/<int:student_id>", methods=["GET", "POST"])
def preferences(student_id):
    if request.method == "GET":
        with db_cursor() as (_, cur):
            return jsonify(load_preferences(cur, student_id))

    data = request.get_json(silent=True) or {}
    noise_pref = data.get("noise_pref") or None
    if noise_pref and noise_pref not in NOISE_LEVELS:
        return jsonify({"error": "Please choose a noise level from the list."}), 400
    try:
        amenities = clean_text(data.get("amenities"), "amenities")
        accessibility = clean_text(data.get("accessibility"), "accessibility")
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    with db_cursor() as (conn, cur):
        cur.execute("SELECT 1 FROM students WHERE student_id = %s;", (student_id,))
        if not cur.fetchone():
            return jsonify({"error": "Student was not found."}), 404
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
            (student_id, noise_pref, amenities, accessibility),
        )
        conn.commit()
    return jsonify({"status": "success"})


# ---------------------------------------------------------------------------
# Best Match
# ---------------------------------------------------------------------------

def find_walk_origin(cur, buildings_by_id, from_building, day, start, end):
    """Work out where the student is walking from, and their next class."""
    origin = None
    origin_label = None
    next_class = None

    if from_building:
        origin = buildings_by_id.get(from_building)
        if origin:
            origin_label = origin["building_name"]

    if day:
        cur.execute(
            """
            SELECT s.course_code, s.end_time, s.building_id
            FROM student_schedules s
            WHERE s.student_id = %s AND s.day_of_week = %s AND s.end_time <= %s
            ORDER BY s.end_time DESC
            LIMIT 1;
            """,
            (DEMO_STUDENT_ID, day, start),
        )
        previous = cur.fetchone()
        if previous and not origin:
            origin = buildings_by_id.get(previous[2])
            if origin:
                origin_label = f"{previous[0]} in {origin['building_name']}"

        cur.execute(
            """
            SELECT s.course_code, s.start_time, s.building_id
            FROM student_schedules s
            WHERE s.student_id = %s AND s.day_of_week = %s AND s.start_time >= %s
            ORDER BY s.start_time
            LIMIT 1;
            """,
            (DEMO_STUDENT_ID, day, end),
        )
        following = cur.fetchone()
        if following:
            next_class = {
                "course_code": following[0],
                "start_time": following[1],
                "building": buildings_by_id.get(following[2]),
            }
    return origin, origin_label, next_class


@app.post("/search_resources")
def search_resources():
    data = request.get_json(silent=True) or {}
    start_text = data.get("start_time")
    end_text = data.get("end_time")
    category = data.get("category") or None
    noise_pref = data.get("noise_pref") or None
    max_walk = data.get("max_walk")
    day_of_week = data.get("day_of_week") or None
    use_saved = bool(data.get("use_preferences"))
    from_building = data.get("from_building_id") or None

    if not start_text or not end_text:
        return jsonify({"error": "Start time and end time are required."}), 400

    try:
        start = parse_time(start_text)
        end = parse_time(end_text)
        max_walk_value = int(max_walk) if max_walk not in (None, "") else None
        from_building = int(from_building) if from_building else None
    except (ValueError, TypeError):
        return jsonify({"error": "Please enter valid times and walking time."}), 400

    if start >= end:
        return jsonify({"error": "End time must be later than start time."}), 400
    if max_walk_value is not None and not 0 < max_walk_value <= 60:
        return jsonify({"error": "Maximum walking time must be between 1 and 60 minutes."}), 400
    if day_of_week and day_of_week not in DAYS:
        return jsonify({"error": "Please choose a day from the list."}), 400
    if noise_pref and noise_pref not in NOISE_LEVELS:
        return jsonify({"error": "Please choose a noise level from the list."}), 400

    with db_cursor() as (_, cur):
        saved = load_preferences(cur, DEMO_STUDENT_ID) if use_saved else {}
        if not noise_pref and saved.get("noise_pref") in NOISE_LEVELS:
            noise_pref = saved["noise_pref"]
        amenities_text = (saved.get("amenities") or "").lower()

        buildings_by_id = {}
        cur.execute("SELECT building_id, building_name, lat, lng FROM buildings;")
        for row in cur.fetchall():
            buildings_by_id[row[0]] = {"building_id": row[0], "building_name": row[1],
                                       "lat": row[2], "lng": row[3]}

        origin, origin_label, next_class = find_walk_origin(
            cur, buildings_by_id, from_building, day_of_week, start, end
        )

        cur.execute(
            """
            SELECT DISTINCT ON (r.resource_id)
                r.resource_id, r.resource_name, c.category_name,
                b.building_name, ss.noise_level, ss.outlet_count,
                wt.walk_minutes, a.start_time, a.end_time,
                r.always_available, r.building_id, r.room_number,
                ss.group_study_allowed, ss.seating_capacity, r.appointment_required
            FROM campus_resources r
            LEFT JOIN resource_categories c ON r.category_id = c.category_id
            LEFT JOIN buildings b ON r.building_id = b.building_id
            LEFT JOIN study_space_details ss ON ss.resource_id = r.resource_id
            LEFT JOIN walking_times wt ON wt.building_id = r.building_id
            LEFT JOIN availability_slots a
                ON a.resource_id = r.resource_id
               AND (%(day)s::text IS NULL OR a.day_of_week = %(day)s)
               AND a.start_time <= %(start)s
               AND a.end_time >= %(end)s
            WHERE (%(category)s::text IS NULL
                   OR COALESCE(c.category_name, 'Uncategorized') = %(category)s)
              AND (a.resource_id IS NOT NULL OR r.always_available)
            ORDER BY r.resource_id, a.end_time DESC NULLS LAST;
            """,
            {"day": day_of_week, "start": start, "end": end, "category": category},
        )
        rows = cur.fetchall()

    window_minutes = (datetime.combine(datetime.min, end)
                      - datetime.combine(datetime.min, start)).seconds // 60
    results = []
    for row in rows:
        (resource_id, name, category_name, building_name, noise_level, outlets,
         fallback_walk, avail_start, avail_end, always_available, building_id,
         room_number, group_ok, capacity, appointment_required) = row

        destination = buildings_by_id.get(building_id)
        walk = walk_minutes_between(origin, destination) if origin else None
        walk_source = "estimate" if walk is not None else None
        if walk is None and fallback_walk is not None:
            walk = fallback_walk
            walk_source = "listed"

        if max_walk_value is not None and walk is not None and walk > max_walk_value:
            continue

        points, possible, reasons = 0, 0, []

        # Time fit: every result is open for the whole window (the query
        # filters out anything that is not), so it always earns these points.
        possible += 30
        points += 30
        if always_available:
            reasons.append("Available any time")
        else:
            reasons.append(f"Open {format_time(avail_start)} – {format_time(avail_end)}, "
                           "covers your whole window")

        # Noise level.
        if noise_pref:
            possible += 30
            if noise_level == noise_pref:
                points += 30
                reasons.append(f"{noise_level} space, matches your preference")
            elif noise_level == "Moderate" or (noise_level and noise_pref == "Moderate"):
                points += 12
                reasons.append(f"{noise_level} space, close to your preference")
            elif noise_level:
                reasons.append(f"{noise_level} space, not your preferred noise level")
            else:
                points += 8
                reasons.append("Noise level not listed")

        # Walking time.
        if origin or max_walk_value is not None or walk is not None:
            possible += 30
            if walk is not None:
                points += max(0, 30 - max(0, walk - 2) * 3)
                if walk == 0:
                    reasons.append("Same building, no walk needed")
                else:
                    reasons.append(f"About {walk} min walk"
                                   + (f" from {origin_label}" if origin_label and walk_source == "estimate" else ""))
            else:
                points += 8
                reasons.append("Walking time not available")

        # Time to spare before the next class.
        if next_class and destination and next_class["building"]:
            to_next = walk_minutes_between(destination, next_class["building"])
            if to_next is not None:
                reasons.append(f"{to_next} min walk to {next_class['course_code']} "
                               f"at {format_time(next_class['start_time'])}")

        # Saved amenities (only when the student opted in).
        if amenities_text:
            if "outlet" in amenities_text:
                possible += 10
                if outlets:
                    points += 10
                    reasons.append(f"{outlets} power outlets")
            if any(word in amenities_text for word in ("group", "whiteboard", "collab")):
                possible += 10
                if group_ok:
                    points += 10
                    reasons.append("Group study allowed")

        if appointment_required:
            reasons.append("Appointment required")

        score = round(100 * points / possible) if possible else 100
        results.append(
            {
                "resource_id": resource_id,
                "name": name,
                "category": category_name or "Uncategorized",
                "building": building_name or "Online / Campus-wide",
                "room_number": room_number,
                "noise_level": noise_level,
                "outlets": outlets,
                "seating_capacity": capacity,
                "walk_minutes": walk,
                "available_start": avail_start.strftime("%H:%M") if avail_start else None,
                "available_end": avail_end.strftime("%H:%M") if avail_end else None,
                "always_available": always_available,
                "score": score,
                "reasons": reasons,
            }
        )

    results.sort(key=lambda item: (
        -item["score"],
        item["walk_minutes"] if item["walk_minutes"] is not None else 999,
        item["name"].lower(),
    ))

    if request.args.get("detail") == "1":
        return jsonify({
            "results": results,
            "context": {
                "walk_from": origin_label,
                "noise_pref": noise_pref,
                "window_minutes": window_minutes,
                "next_class": (
                    f"{next_class['course_code']} at {format_time(next_class['start_time'])}"
                    if next_class else None
                ),
            },
        })
    return jsonify(results)


# ---------------------------------------------------------------------------
# Suggest a resource
# ---------------------------------------------------------------------------

@app.post("/submit_resource")
def submit_resource():
    data = request.get_json(silent=True) or {}

    # Hidden field that people never see; bots tend to fill it in.
    if data.get("website"):
        return jsonify({"message": "Submitted!"}), 201

    try:
        resource_name = clean_text(data.get("resource_name"), "resource_name")
        room_number = clean_text(data.get("room_number"), "room_number")
        description = clean_text(data.get("description"), "description")
        official_url = clean_text(data.get("official_url"), "official_url")
        category_id = int(data["category_id"]) if data.get("category_id") else None
        building_id = int(data["building_id"]) if data.get("building_id") else None
    except ValueError as error:
        message = str(error) if "characters" in str(error) else \
            "Please check the form and try again."
        return jsonify({"error": message}), 400

    if not resource_name:
        return jsonify({"error": "Resource name is required."}), 400
    if official_url and not safe_url(official_url):
        return jsonify({"error": "Website must start with http:// or https://."}), 400

    with db_cursor() as (conn, cur):
        if category_id is not None:
            cur.execute("SELECT 1 FROM resource_categories WHERE category_id = %s;",
                        (category_id,))
            if not cur.fetchone():
                return jsonify({"error": "Please choose a category from the list."}), 400
        if building_id is not None:
            cur.execute("SELECT 1 FROM buildings WHERE building_id = %s;", (building_id,))
            if not cur.fetchone():
                return jsonify({"error": "Please choose a building from the list."}), 400

        cur.execute(
            "SELECT 1 FROM campus_resources WHERE LOWER(resource_name) = LOWER(%s);",
            (resource_name,),
        )
        if cur.fetchone():
            return jsonify({"error": "That resource is already listed."}), 409
        cur.execute(
            """
            SELECT 1 FROM pending_resources
            WHERE LOWER(resource_name) = LOWER(%s) AND status = 'pending';
            """,
            (resource_name,),
        )
        if cur.fetchone():
            return jsonify({"error": "Someone already suggested this resource. "
                                     "It is waiting for review."}), 409

        cur.execute(
            """
            INSERT INTO pending_resources
                (resource_name, category_id, building_id, room_number,
                 description, official_url, always_available)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
            """,
            (
                resource_name,
                category_id,
                building_id,
                room_number,
                description,
                official_url,
                bool(data.get("always_available")),
            ),
        )
        conn.commit()
    return jsonify({"message": "Submitted!"}), 201


# ---------------------------------------------------------------------------
# Admin review
# ---------------------------------------------------------------------------

@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    if is_admin():
        return redirect("/admin.html")

    error_message = None
    if not ADMIN_PASSWORD:
        error_message = ("Admin review is turned off. Set the ADMIN_PASSWORD "
                         "environment variable to turn it on.")
    elif request.method == "POST":
        password = request.form.get("password", "")
        if hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
            session.clear()
            session.permanent = True
            session["is_admin"] = True
            return redirect("/admin.html")
        error_message = "That password is not correct."
    return render_template("admin_login.html", error_message=error_message,
                           admin_enabled=bool(ADMIN_PASSWORD))


@app.post("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("index"))


@app.get("/api/pending_resources")
@admin_required
def pending_resources():
    with db_cursor() as (_, cur):
        cur.execute(
            """
            SELECT p.pending_id, p.resource_name, c.category_name,
                   b.building_name, p.room_number, p.description,
                   p.submitted_at, p.official_url, p.always_available,
                   p.category_id, p.building_id
            FROM pending_resources p
            LEFT JOIN resource_categories c ON p.category_id = c.category_id
            LEFT JOIN buildings b ON p.building_id = b.building_id
            WHERE p.status = 'pending'
            ORDER BY p.submitted_at DESC;
            """
        )
        rows = cur.fetchall()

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
                "official_url": safe_url(row[7]),
                "always_available": row[8],
                "category_id": row[9],
                "building_id": row[10],
            }
            for row in rows
        ]
    )


@app.post("/api/pending_resources/<int:pending_id>/<action>")
@admin_required
def review_resource(pending_id, action):
    if action not in {"approve", "reject"}:
        return jsonify({"error": "Invalid review action."}), 400
    if not request.is_json:
        return jsonify({"error": "Expected a JSON request."}), 400

    data = request.get_json(silent=True) or {}
    try:
        category_override = int(data["category_id"]) if data.get("category_id") else None
        building_override = int(data["building_id"]) if data.get("building_id") else None
        hours_days = [day for day in (data.get("days") or []) if day in DAYS]
        hours_start = parse_time(data.get("start_time")) if data.get("start_time") else None
        hours_end = parse_time(data.get("end_time")) if data.get("end_time") else None
    except (ValueError, TypeError):
        return jsonify({"error": "Please check the category, building and hours."}), 400

    with db_cursor() as (conn, cur):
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
            (name, category_id, building_id, room_number,
             description, official_url, always_available) = row
            if "category_id" in data:
                category_id = category_override
            if "building_id" in data:
                building_id = building_override
            if "always_available" in data:
                always_available = bool(data.get("always_available"))

            if not always_available:
                hours_days = hours_days or DAYS[:5]
                hours_start = hours_start or parse_time("08:00")
                hours_end = hours_end or parse_time("17:00")
                if hours_start >= hours_end:
                    return jsonify({"error": "Closing time must be after opening time."}), 400

            cur.execute(
                """
                SELECT resource_id FROM campus_resources
                WHERE LOWER(resource_name) = LOWER(%s)
                  AND building_id IS NOT DISTINCT FROM %s;
                """,
                (name, building_id),
            )
            existing = cur.fetchone()
            if existing:
                resource_id = existing[0]
                cur.execute(
                    "UPDATE campus_resources SET description = %s WHERE resource_id = %s;",
                    (description, resource_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO campus_resources
                        (resource_name, category_id, building_id, room_number,
                         description, official_url, always_available)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING resource_id;
                    """,
                    (name, category_id, building_id, room_number,
                     description, safe_url(official_url), always_available),
                )
                resource_id = cur.fetchone()[0]

            if not always_available:
                for day in hours_days:
                    cur.execute(
                        """
                        INSERT INTO availability_slots
                            (resource_id, day_of_week, start_time, end_time)
                        SELECT %s, %s, %s, %s
                        WHERE NOT EXISTS (
                            SELECT 1 FROM availability_slots a
                            WHERE a.resource_id = %s AND a.day_of_week = %s
                        );
                        """,
                        (resource_id, day, hours_start, hours_end, resource_id, day),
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


if __name__ == "__main__":
    app.run(debug=True)
