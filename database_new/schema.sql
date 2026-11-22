--
-- PostgreSQL database dump
--

\restrict ADw1jINwa8hSKmsnDY9suWgMVvX9DFGglx6CwvUyg7pWceFh5H0sKqu5j2ondZ0

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.7

-- Started on 2026-11-16 16:28:41 PST

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- TOC entry 226 (class 1259 OID 16543)
-- Name: availability_slots; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.availability_slots (
    availability_id integer NOT NULL,
    resource_id integer NOT NULL,
    day_of_week character varying(9) NOT NULL,
    start_time time without time zone NOT NULL,
    end_time time without time zone NOT NULL,
    CONSTRAINT valid_day CHECK (((day_of_week)::text = ANY ((ARRAY['Monday'::character varying, 'Tuesday'::character varying, 'Wednesday'::character varying, 'Thursday'::character varying, 'Friday'::character varying, 'Saturday'::character varying, 'Sunday'::character varying])::text[]))),
    CONSTRAINT valid_time_range CHECK ((start_time < end_time))
);


--
-- TOC entry 225 (class 1259 OID 16542)
-- Name: availability_slots_availability_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.availability_slots_availability_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3917 (class 0 OID 0)
-- Dependencies: 225
-- Name: availability_slots_availability_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.availability_slots_availability_id_seq OWNED BY public.availability_slots.availability_id;


--
-- TOC entry 222 (class 1259 OID 16504)
-- Name: buildings; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.buildings (
    building_id integer NOT NULL,
    building_code character varying(20) NOT NULL,
    building_name character varying(150) NOT NULL,
    address character varying(255),
    lat double precision,
    lng double precision
);


--
-- TOC entry 221 (class 1259 OID 16503)
-- Name: buildings_building_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.buildings_building_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3918 (class 0 OID 0)
-- Dependencies: 221
-- Name: buildings_building_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.buildings_building_id_seq OWNED BY public.buildings.building_id;


--
-- TOC entry 224 (class 1259 OID 16516)
-- Name: campus_resources; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.campus_resources (
    resource_id integer NOT NULL,
    category_id integer NOT NULL,
    building_id integer NOT NULL,
    resource_name character varying(150) NOT NULL,
    description text,
    room_number character varying(30),
    official_url text,
    appointment_required boolean DEFAULT false NOT NULL
);


--
-- TOC entry 223 (class 1259 OID 16515)
-- Name: campus_resources_resource_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.campus_resources_resource_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3919 (class 0 OID 0)
-- Dependencies: 223
-- Name: campus_resources_resource_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.campus_resources_resource_id_seq OWNED BY public.campus_resources.resource_id;


--
-- TOC entry 234 (class 1259 OID 16692)
-- Name: operating_hours; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.operating_hours (
    resource_id integer NOT NULL,
    open_time time without time zone,
    close_time time without time zone
);


--
-- TOC entry 220 (class 1259 OID 16491)
-- Name: resource_categories; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.resource_categories (
    category_id integer NOT NULL,
    category_name character varying(100) NOT NULL,
    description text
);


--
-- TOC entry 219 (class 1259 OID 16490)
-- Name: resource_categories_category_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.resource_categories_category_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3920 (class 0 OID 0)
-- Dependencies: 219
-- Name: resource_categories_category_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.resource_categories_category_id_seq OWNED BY public.resource_categories.category_id;


--
-- TOC entry 232 (class 1259 OID 16635)
-- Name: student_preferences; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.student_preferences (
    student_id integer NOT NULL,
    noise_pref character varying(20),
    amenities text,
    accessibility text
);


--
-- TOC entry 231 (class 1259 OID 16612)
-- Name: student_schedules; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.student_schedules (
    schedule_id integer NOT NULL,
    student_id integer NOT NULL,
    course_code character varying(20) NOT NULL,
    day_of_week character varying(10) NOT NULL,
    start_time time without time zone NOT NULL,
    end_time time without time zone NOT NULL,
    building_id integer NOT NULL
);


--
-- TOC entry 230 (class 1259 OID 16611)
-- Name: student_schedules_schedule_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.student_schedules_schedule_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3921 (class 0 OID 0)
-- Dependencies: 230
-- Name: student_schedules_schedule_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.student_schedules_schedule_id_seq OWNED BY public.student_schedules.schedule_id;


--
-- TOC entry 229 (class 1259 OID 16598)
-- Name: students; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.students (
    student_id integer NOT NULL,
    red_id character varying(10) NOT NULL,
    student_name character varying(150) NOT NULL,
    email character varying(150)
);


--
-- TOC entry 228 (class 1259 OID 16597)
-- Name: students_student_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.students_student_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


--
-- TOC entry 3922 (class 0 OID 0)
-- Dependencies: 228
-- Name: students_student_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.students_student_id_seq OWNED BY public.students.student_id;


--
-- TOC entry 227 (class 1259 OID 16561)
-- Name: study_space_details; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.study_space_details (
    resource_id integer NOT NULL,
    noise_level character varying(20) NOT NULL,
    seating_capacity integer,
    outlet_count integer DEFAULT 0 NOT NULL,
    group_study_allowed boolean DEFAULT false NOT NULL,
    reservation_required boolean DEFAULT false NOT NULL,
    CONSTRAINT valid_noise_level CHECK (((noise_level)::text = ANY ((ARRAY['Quiet'::character varying, 'Moderate'::character varying, 'Collaborative'::character varying])::text[]))),
    CONSTRAINT valid_outlet_count CHECK ((outlet_count >= 0)),
    CONSTRAINT valid_seating_capacity CHECK ((seating_capacity > 0))
);


--
-- TOC entry 233 (class 1259 OID 16680)
-- Name: walking_times; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.walking_times (
    building_id integer NOT NULL,
    walk_minutes integer NOT NULL
);


--
-- TOC entry 3715 (class 2604 OID 16546)
-- Name: availability_slots availability_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.availability_slots ALTER COLUMN availability_id SET DEFAULT nextval('public.availability_slots_availability_id_seq'::regclass);


--
-- TOC entry 3712 (class 2604 OID 16507)
-- Name: buildings building_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.buildings ALTER COLUMN building_id SET DEFAULT nextval('public.buildings_building_id_seq'::regclass);


--
-- TOC entry 3713 (class 2604 OID 16519)
-- Name: campus_resources resource_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campus_resources ALTER COLUMN resource_id SET DEFAULT nextval('public.campus_resources_resource_id_seq'::regclass);


--
-- TOC entry 3711 (class 2604 OID 16494)
-- Name: resource_categories category_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_categories ALTER COLUMN category_id SET DEFAULT nextval('public.resource_categories_category_id_seq'::regclass);


--
-- TOC entry 3720 (class 2604 OID 16615)
-- Name: student_schedules schedule_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_schedules ALTER COLUMN schedule_id SET DEFAULT nextval('public.student_schedules_schedule_id_seq'::regclass);


--
-- TOC entry 3719 (class 2604 OID 16601)
-- Name: students student_id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students ALTER COLUMN student_id SET DEFAULT nextval('public.students_student_id_seq'::regclass);


--
-- TOC entry 3739 (class 2606 OID 16555)
-- Name: availability_slots availability_slots_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.availability_slots
    ADD CONSTRAINT availability_slots_pkey PRIMARY KEY (availability_id);


--
-- TOC entry 3731 (class 2606 OID 16514)
-- Name: buildings buildings_building_code_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.buildings
    ADD CONSTRAINT buildings_building_code_key UNIQUE (building_code);


--
-- TOC entry 3733 (class 2606 OID 16512)
-- Name: buildings buildings_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.buildings
    ADD CONSTRAINT buildings_pkey PRIMARY KEY (building_id);


--
-- TOC entry 3735 (class 2606 OID 16529)
-- Name: campus_resources campus_resources_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campus_resources
    ADD CONSTRAINT campus_resources_pkey PRIMARY KEY (resource_id);


--
-- TOC entry 3755 (class 2606 OID 16697)
-- Name: operating_hours operating_hours_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.operating_hours
    ADD CONSTRAINT operating_hours_pkey PRIMARY KEY (resource_id);


--
-- TOC entry 3727 (class 2606 OID 16502)
-- Name: resource_categories resource_categories_category_name_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_categories
    ADD CONSTRAINT resource_categories_category_name_key UNIQUE (category_name);


--
-- TOC entry 3729 (class 2606 OID 16500)
-- Name: resource_categories resource_categories_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.resource_categories
    ADD CONSTRAINT resource_categories_pkey PRIMARY KEY (category_id);


--
-- TOC entry 3751 (class 2606 OID 16642)
-- Name: student_preferences student_preferences_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_preferences
    ADD CONSTRAINT student_preferences_pkey PRIMARY KEY (student_id);


--
-- TOC entry 3749 (class 2606 OID 16624)
-- Name: student_schedules student_schedules_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_schedules
    ADD CONSTRAINT student_schedules_pkey PRIMARY KEY (schedule_id);


--
-- TOC entry 3743 (class 2606 OID 16610)
-- Name: students students_email_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_email_key UNIQUE (email);


--
-- TOC entry 3745 (class 2606 OID 16606)
-- Name: students students_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_pkey PRIMARY KEY (student_id);


--
-- TOC entry 3747 (class 2606 OID 16608)
-- Name: students students_red_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.students
    ADD CONSTRAINT students_red_id_key UNIQUE (red_id);


--
-- TOC entry 3741 (class 2606 OID 16576)
-- Name: study_space_details study_space_details_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_space_details
    ADD CONSTRAINT study_space_details_pkey PRIMARY KEY (resource_id);


--
-- TOC entry 3737 (class 2606 OID 16531)
-- Name: campus_resources unique_resource_location; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campus_resources
    ADD CONSTRAINT unique_resource_location UNIQUE (resource_name, building_id);


--
-- TOC entry 3753 (class 2606 OID 16686)
-- Name: walking_times walking_times_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walking_times
    ADD CONSTRAINT walking_times_pkey PRIMARY KEY (building_id);


--
-- TOC entry 3758 (class 2606 OID 16556)
-- Name: availability_slots fk_availability_resource; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.availability_slots
    ADD CONSTRAINT fk_availability_resource FOREIGN KEY (resource_id) REFERENCES public.campus_resources(resource_id) ON DELETE CASCADE;


--
-- TOC entry 3756 (class 2606 OID 16537)
-- Name: campus_resources fk_resource_building; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campus_resources
    ADD CONSTRAINT fk_resource_building FOREIGN KEY (building_id) REFERENCES public.buildings(building_id);


--
-- TOC entry 3757 (class 2606 OID 16532)
-- Name: campus_resources fk_resource_category; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.campus_resources
    ADD CONSTRAINT fk_resource_category FOREIGN KEY (category_id) REFERENCES public.resource_categories(category_id);


--
-- TOC entry 3759 (class 2606 OID 16577)
-- Name: study_space_details fk_study_space_resource; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.study_space_details
    ADD CONSTRAINT fk_study_space_resource FOREIGN KEY (resource_id) REFERENCES public.campus_resources(resource_id) ON DELETE CASCADE;


--
-- TOC entry 3764 (class 2606 OID 16698)
-- Name: operating_hours operating_hours_resource_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.operating_hours
    ADD CONSTRAINT operating_hours_resource_id_fkey FOREIGN KEY (resource_id) REFERENCES public.campus_resources(resource_id);


--
-- TOC entry 3762 (class 2606 OID 16643)
-- Name: student_preferences student_preferences_student_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_preferences
    ADD CONSTRAINT student_preferences_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id);


--
-- TOC entry 3760 (class 2606 OID 16630)
-- Name: student_schedules student_schedules_building_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_schedules
    ADD CONSTRAINT student_schedules_building_id_fkey FOREIGN KEY (building_id) REFERENCES public.buildings(building_id);


--
-- TOC entry 3761 (class 2606 OID 16625)
-- Name: student_schedules student_schedules_student_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.student_schedules
    ADD CONSTRAINT student_schedules_student_id_fkey FOREIGN KEY (student_id) REFERENCES public.students(student_id);


--
-- TOC entry 3763 (class 2606 OID 16687)
-- Name: walking_times walking_times_building_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.walking_times
    ADD CONSTRAINT walking_times_building_id_fkey FOREIGN KEY (building_id) REFERENCES public.buildings(building_id);


-- Completed on 2026-11-16 16:28:49 PST

--
-- PostgreSQL database dump complete
--

\unrestrict ADw1jINwa8hSKmsnDY9suWgMVvX9DFGglx6CwvUyg7pWceFh5H0sKqu5j2ondZ0

