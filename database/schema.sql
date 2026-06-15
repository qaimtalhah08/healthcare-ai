-- ============================================================
--  Healthcare AI Platform — Database Schema (PostgreSQL)
--  Runs automatically on first container start (before seed.sql)
-- ============================================================

-- Clean slate (safe to re-run during development)
DROP TABLE IF EXISTS audit_log        CASCADE;
DROP TABLE IF EXISTS tickets          CASCADE;
DROP TABLE IF EXISTS appointments     CASCADE;
DROP TABLE IF EXISTS appointment_slots CASCADE;
DROP TABLE IF EXISTS doctors          CASCADE;
DROP TABLE IF EXISTS patients         CASCADE;

-- ------------------------------------------------------------
-- PATIENTS
--   Holds PII (full_name, phone, email, medical_note) — this is
--   exactly the data the PII masking layer protects.
-- ------------------------------------------------------------
CREATE TABLE patients (
    id            VARCHAR(20)  PRIMARY KEY,          -- e.g. 'p-1001'
    full_name     VARCHAR(120) NOT NULL,
    phone         VARCHAR(20),                       -- NULL until patient adds it
    email         VARCHAR(160) NOT NULL,
    date_of_birth DATE,                              -- NULL until patient adds it
    medical_note  TEXT,                              -- sensitive: masked for agents
    keycloak_id   VARCHAR(60)  UNIQUE,               -- links to Keycloak user
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- DOCTORS
-- ------------------------------------------------------------
CREATE TABLE doctors (
    id             VARCHAR(20)  PRIMARY KEY,         -- e.g. 'd-2001'
    full_name      VARCHAR(120) NOT NULL,
    specialization VARCHAR(80)  NOT NULL,
    room_no        VARCHAR(10),
    keycloak_id    VARCHAR(60)  UNIQUE,              -- links to Keycloak user (NULL for seed)
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- APPOINTMENT SLOTS
--   Available time slots per doctor. The agent suggests these.
-- ------------------------------------------------------------
CREATE TABLE appointment_slots (
    id         VARCHAR(20)  PRIMARY KEY,             -- e.g. 'slot-3001'
    doctor_id  VARCHAR(20)  NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    start_time TIMESTAMPTZ  NOT NULL,
    end_time   TIMESTAMPTZ  NOT NULL,
    is_booked  BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- APPOINTMENTS (bookings)
--   status flow: pending -> confirmed -> cancelled
--   confirmed_by = support agent who finalized (human-in-the-loop)
-- ------------------------------------------------------------
CREATE TABLE appointments (
    id           VARCHAR(20)  PRIMARY KEY,           -- e.g. 'apt-4001'
    patient_id   VARCHAR(20)  NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    slot_id      VARCHAR(20)  NOT NULL REFERENCES appointment_slots(id) ON DELETE RESTRICT,
    status       VARCHAR(20)  NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    confirmed_by VARCHAR(60),                        -- agent's keycloak id, NULL until confirmed
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- TICKETS
--   AI auto-creates these from patient complaints/issues.
--   priority is assigned by the agent; status worked by agents.
-- ------------------------------------------------------------
CREATE TABLE tickets (
    id          VARCHAR(20)  PRIMARY KEY,            -- e.g. 'tkt-5001'
    patient_id  VARCHAR(20)  NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    subject     VARCHAR(160) NOT NULL,
    description TEXT         NOT NULL,
    priority    VARCHAR(10)  NOT NULL DEFAULT 'medium'
                CHECK (priority IN ('low', 'medium', 'high')),
    status      VARCHAR(15)  NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'in_progress', 'resolved')),
    assigned_to VARCHAR(60),                         -- agent's keycloak id
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- AUDIT LOG
--   Every sensitive action (who, what, when) — required for
--   healthcare compliance. details = flexible JSON payload.
-- ------------------------------------------------------------
CREATE TABLE audit_log (
    id          BIGSERIAL    PRIMARY KEY,
    actor_id    VARCHAR(60),                         -- keycloak id (NULL = system/agent)
    actor_role  VARCHAR(20)  NOT NULL,               -- patient | agent | admin | system
    action      VARCHAR(60)  NOT NULL,               -- e.g. 'create_ticket', 'view_patient'
    entity_type VARCHAR(40),                         -- e.g. 'ticket', 'appointment'
    entity_id   VARCHAR(20),
    details     JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ------------------------------------------------------------
-- INDEXES (common lookups)
-- ------------------------------------------------------------
CREATE INDEX idx_slots_doctor       ON appointment_slots(doctor_id);
CREATE INDEX idx_slots_available    ON appointment_slots(is_booked) WHERE is_booked = FALSE;
CREATE INDEX idx_appointments_patient ON appointments(patient_id);
CREATE INDEX idx_tickets_patient    ON tickets(patient_id);
CREATE INDEX idx_tickets_status     ON tickets(status);
CREATE INDEX idx_audit_actor        ON audit_log(actor_id);
CREATE INDEX idx_audit_created      ON audit_log(created_at);