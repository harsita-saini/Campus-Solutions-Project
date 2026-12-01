-- Campus Solutions: improvements migration
--
-- Safe to run more than once. Run it against the live database after
-- deploying the new code (pgAdmin Query Tool or psql).
--
--   psql "$DATABASE_URL" -f database_new/improvements_migration.sql
--
-- The site keeps working if this has not been run yet; running it adds the
-- demo schedule, building coordinates for walking times, a few indexes and
-- some data clean-up.

BEGIN;

-- ---------------------------------------------------------------------
-- 1. Columns and tables the application relies on
--    (already present on the live database; listed here so a fresh
--     database built from schema.sql matches it)
-- ---------------------------------------------------------------------

-- Older copies of the project only had building_id and building_name.
-- Add the fields needed by walking-time estimates and the demo schedule.
ALTER TABLE public.buildings
    ADD COLUMN IF NOT EXISTS building_code character varying(20),
    ADD COLUMN IF NOT EXISTS lat double precision,
    ADD COLUMN IF NOT EXISTS lng double precision;

UPDATE public.buildings
SET building_code = CASE building_name
    WHEN 'Love Library' THEN 'LOVE'
    WHEN 'Student Services West' THEN 'SSW'
    WHEN 'Calpulli Center' THEN 'CALPULLI'
    ELSE 'B' || building_id::text
END
WHERE building_code IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_buildings_building_code
    ON public.buildings (building_code);

ALTER TABLE public.campus_resources
    ADD COLUMN IF NOT EXISTS always_available boolean NOT NULL DEFAULT false;
ALTER TABLE public.campus_resources ALTER COLUMN category_id DROP NOT NULL;
ALTER TABLE public.campus_resources ALTER COLUMN building_id DROP NOT NULL;

CREATE TABLE IF NOT EXISTS public.pending_resources (
    pending_id serial PRIMARY KEY,
    resource_name character varying(150) NOT NULL,
    category_id integer REFERENCES public.resource_categories(category_id),
    building_id integer REFERENCES public.buildings(building_id),
    room_number character varying(30),
    description text,
    official_url text,
    always_available boolean NOT NULL DEFAULT false,
    status character varying(20) NOT NULL DEFAULT 'pending',
    submitted_at timestamp without time zone NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- 2. Indexes for the queries the site runs most
-- ---------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_availability_resource_day
    ON public.availability_slots (resource_id, day_of_week);
CREATE INDEX IF NOT EXISTS idx_schedules_student_day
    ON public.student_schedules (student_id, day_of_week);
CREATE INDEX IF NOT EXISTS idx_pending_status
    ON public.pending_resources (status, submitted_at);

-- ---------------------------------------------------------------------
-- 3. Data clean-up for the live listings
-- ---------------------------------------------------------------------

-- "Calpulli Center, Third floor, Calpuli centre" -> "Calpulli Center, 3rd Floor"
UPDATE public.campus_resources
SET room_number = '3rd Floor'
WHERE resource_name = 'Basic Needs Center'
  AND room_number ILIKE 'Third floor%';

-- "Love Library, Library" -> "Love Library"
UPDATE public.campus_resources
SET room_number = NULL
WHERE resource_name = 'Writing Center'
  AND room_number = 'Library';

-- Use one floor style everywhere ("2nd Floor" instead of "Second Floor").
UPDATE public.campus_resources SET room_number = '1st Floor' WHERE room_number ILIKE 'First Floor';
UPDATE public.campus_resources SET room_number = '2nd Floor' WHERE room_number ILIKE 'Second Floor';
UPDATE public.campus_resources SET room_number = '3rd Floor' WHERE room_number ILIKE 'Third Floor';
UPDATE public.campus_resources SET room_number = '4th Floor' WHERE room_number ILIKE 'Fourth Floor';

-- ---------------------------------------------------------------------
-- 4. Building coordinates (used to estimate walking times)
--    Approximate positions on the SDSU campus. Double-check them on a
--    map and adjust if needed; walking estimates update automatically.
-- ---------------------------------------------------------------------

UPDATE public.buildings SET lat = 32.77520, lng = -117.07120
WHERE building_name = 'Love Library' AND lat IS NULL;
UPDATE public.buildings SET lat = 32.77700, lng = -117.07270
WHERE building_name = 'Student Services West' AND lat IS NULL;
UPDATE public.buildings SET lat = 32.77440, lng = -117.06990
WHERE building_name = 'Calpulli Center' AND lat IS NULL;

-- Two classroom buildings so the demo schedule has realistic classes.
SELECT setval('public.buildings_building_id_seq',
              GREATEST((SELECT MAX(building_id) FROM public.buildings), 1));
INSERT INTO public.buildings (building_code, building_name, lat, lng)
VALUES ('GMCS', 'Geology, Mathematics and Computer Science', 32.77760, -117.07140),
       ('E', 'Engineering Building', 32.77690, -117.07050)
ON CONFLICT (building_code) DO NOTHING;

-- ---------------------------------------------------------------------
-- 5. Demo student and schedule (only added when the demo student has
--    no classes yet, so real data is never overwritten)
-- ---------------------------------------------------------------------

INSERT INTO public.students (student_id, red_id, student_name, email)
VALUES (1, '000000001', 'Demo Student', 'demo.student@sdsu.edu')
ON CONFLICT DO NOTHING;
SELECT setval('public.students_student_id_seq',
              GREATEST((SELECT MAX(student_id) FROM public.students), 1));

SELECT setval('public.student_schedules_schedule_id_seq',
              GREATEST((SELECT MAX(schedule_id) FROM public.student_schedules), 1));

INSERT INTO public.student_schedules
    (student_id, course_code, day_of_week, start_time, end_time, building_id)
SELECT 1, demo.course_code, demo.day_of_week, demo.start_time::time,
       demo.end_time::time, b.building_id
FROM (VALUES
        ('CS 514', 'Monday',    '09:30', '10:45', 'GMCS'),
        ('CS 560', 'Monday',    '13:00', '14:15', 'E'),
        ('CS 514', 'Wednesday', '09:30', '10:45', 'GMCS'),
        ('CS 560', 'Wednesday', '13:00', '14:15', 'E'),
        ('CS 550', 'Tuesday',   '11:00', '12:15', 'GMCS'),
        ('STAT 550', 'Tuesday', '15:30', '16:45', 'GMCS'),
        ('CS 550', 'Thursday',  '11:00', '12:15', 'GMCS'),
        ('STAT 550', 'Thursday','15:30', '16:45', 'GMCS')
     ) AS demo(course_code, day_of_week, start_time, end_time, building_code)
JOIN public.buildings b ON b.building_code = demo.building_code
WHERE NOT EXISTS (
    SELECT 1 FROM public.student_schedules WHERE student_id = 1
);

COMMIT;
