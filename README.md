# Campus Solutions

Campus Solutions is a database-driven application that helps students find campus resources available on a selected day and time.

## Problem

Campus resource information is spread across different university websites and department pages. Students may have difficulty quickly determining which resources are available when they need them.

## Features

- **Find Resources**: browse every campus resource, search by keyword, and filter by category, day and time. Each card shows whether it is open right now (San Diego time) and its weekly hours. Filtered results have their own URL, so they can be bookmarked or shared.
- **Best Match**: ranks resources that are open for your whole free window by noise level, estimated walking time from your previous class, time to reach your next class, and your saved amenities. Every result explains why it was ranked where it is.
- **My Schedule**: add and remove classes. Gaps of 30 minutes or more between classes get a one-click "Find a study spot" search.
- **Preferences**: save a noise level, amenities and accessibility needs. Best Match uses them automatically.
- **Suggest a Resource**: students can submit missing resources with a category and building. Suggestions are checked for duplicates and unsafe links.
- **Admin Review** (password protected): the team approves or rejects suggestions and sets the category, building and opening hours before a resource goes live.

## Database Design

The PostgreSQL database currently contains five related tables:

- `resource_categories`
- `buildings`
- `campus_resources`
- `availability_slots`
- `study_space_details`

Primary keys uniquely identify records. Foreign keys connect resources with categories, buildings, availability records, and study-space details. Constraints help prevent invalid data.

## Technologies

- PostgreSQL
- pgAdmin
- Python
- Flask
- HTML
- CSS
- Git and GitHub

## Project Structure

- `website/app.py` is the Flask application (all routes and database queries).
- `website/templates/` contains the pages. Every page extends `base.html`, which holds the shared header, navigation and footer.
- `website/static/css/style.css` contains the styles, and `website/static/js/app.js` the small shared JavaScript helpers.
- `website_new/Backend/db.py` creates the PostgreSQL connection used by `website/app.py`.
- `database_new/schema.sql` contains the original table structure.
- `database_new/improvements_migration.sql` adds indexes, data clean-up, building coordinates for walking times and a demo schedule. It is safe to run more than once.
- `README.md` contains the project description and setup information.

## Running the Application Locally

1. Install PostgreSQL and Python 3.10 or newer.
2. Create a PostgreSQL database named `campus_solutions`.
3. Import `database_new/schema.sql`, then add your resource data.
4. Run `database_new/improvements_migration.sql`.
5. Open the `website` folder in Terminal.
6. Create and activate a Python virtual environment:
   `python3 -m venv .venv` and then `source .venv/bin/activate` (Windows: `.venv\Scripts\activate`).
7. Install the packages: `pip install -r requirements.txt`.
8. Copy `.env.example` to `.env` and fill in your database connection and an admin password.
9. Run `python app.py`.
10. Open `http://127.0.0.1:5000`.

## Deployment (Render)

Set these environment variables on the Render web service:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string (already set). |
| `ADMIN_PASSWORD` | Password for the Admin Review page. If it is not set, admin review is turned off. |
| `SECRET_KEY` | Long random string used to sign the admin login cookie. |

After deploying, run `database_new/improvements_migration.sql` once against the live database. `/healthz` returns `{"status": "ok"}` and can be used as Render's health check path.

## Current Limitations

The prototype uses a small demonstration dataset and a single demo student, so there are no individual student accounts yet. Walking times are estimates calculated from approximate building coordinates. Opening hours are entered by the team and are not synced with official department pages.

## Planned Development

The project will continue to grow throughout the semester. Planned improvements include student accounts, additional campus resources and buildings, a campus map view, weekend and holiday hours, and automated tests.

## Team Members

- Harshita
- Diya
- Bhargavi
- Shamim
- Aishwarya

## AI Assistance

AI tools were used for brainstorming, explanations, starter code, and debugging assistance. The team reviewed, tested, corrected, and adapted the submitted work and is responsible for the final implementation.