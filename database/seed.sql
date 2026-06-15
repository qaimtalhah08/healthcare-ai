-- ============================================================
--  Healthcare AI Platform — Seed Data (fake/demo, UK-based)
--  Runs automatically AFTER schema.sql on first container start.
--  Phone numbers use Ofcom's reserved fictional range (07700 900xxx).
-- ============================================================

-- ------------------------------------------------------------
-- PATIENTS  (keycloak_id links to a Keycloak login user)
-- ------------------------------------------------------------
INSERT INTO patients (id, full_name, phone, email, date_of_birth, medical_note, keycloak_id) VALUES
  ('p-1001', 'Emily Carter',      '+447700900001', 'emily.carter@example.com',     '1991-04-12', 'Type 2 diabetes, on metformin 500mg',          'kc-emily'),
  ('p-1002', 'James Whitfield',   '+447700900002', 'james.whitfield@example.com',  '1985-11-03', 'Hypertension, routine follow-up',              'kc-james'),
  ('p-1003', 'Sophie Bennett',    '+447700900003', 'sophie.bennett@example.com',   '1998-07-22', 'Seasonal allergy, prescribed antihistamine',   'kc-sophie'),
  ('p-1004', 'Oliver Hughes',     '+447700900004', 'oliver.hughes@example.com',    '1979-01-30', 'Post-surgery knee rehabilitation',             'kc-oliver'),
  ('p-1005', 'Charlotte Reed',    '+447700900005', 'charlotte.reed@example.com',   '2002-09-15', 'Asthma, uses inhaler as needed',               'kc-charlotte'),
  ('p-1006', 'Daniel Foster',     '+447700900006', 'daniel.foster@example.com',    '1968-12-08', 'High cholesterol, on statins',                 'kc-daniel'),
  ('p-1007', 'Grace Thompson',    '+447700900007', 'grace.thompson@example.com',   '1995-03-19', 'Migraine, prescribed sumatriptan',             'kc-grace'),
  ('p-1008', 'Harry Walsh',       '+447700900008', 'harry.walsh@example.com',      '1973-06-27', 'Lower back pain, physiotherapy ongoing',       'kc-harry'),
  ('p-1009', 'Amelia Clarke',     '+447700900009', 'amelia.clarke@example.com',    '2000-10-05', 'Eczema, topical steroid cream',                'kc-amelia'),
  ('p-1010', 'Thomas Wright',     '+447700900010', 'thomas.wright@example.com',    '1988-02-14', 'Anxiety, referred to counselling',             'kc-thomas'),
  ('p-1011', 'Isabella Morgan',   '+447700900011', 'isabella.morgan@example.com',  '1965-08-23', 'Osteoarthritis, pain management',              'kc-isabella'),
  ('p-1012', 'Jack Dawson',       '+447700900012', 'jack.dawson@example.com',      '1992-12-01', 'Vitamin D deficiency, supplements prescribed', 'kc-jack');

-- ------------------------------------------------------------
-- DOCTORS
-- ------------------------------------------------------------
INSERT INTO doctors (id, full_name, specialization, room_no, keycloak_id) VALUES
  ('d-2001', 'Dr. Richard Hale',   'General Physician', 'A-12', 'kc-doctor'),
  ('d-2002', 'Dr. Susan Patel',    'Cardiologist',      'B-04', 'kc-doctor2'),
  ('d-2003', 'Dr. Andrew Coleman', 'Orthopedic',        'C-09', 'kc-doctor3'),
  ('d-2004', 'Dr. Laura Bennett',  'Dermatologist',     'A-07', 'kc-doctor4'),
  ('d-2005', 'Dr. Michael Osei',   'Paediatrician',     'D-03', 'kc-doctor5'),
  ('d-2006', 'Dr. Rachel Nguyen',  'Neurologist',       'B-11', 'kc-doctor6');

-- ------------------------------------------------------------
-- APPOINTMENT SLOTS  (future slots, BST +01; some booked, most open)
-- ------------------------------------------------------------
INSERT INTO appointment_slots (id, doctor_id, start_time, end_time, is_booked) VALUES
  ('slot-3001', 'd-2001', '2026-06-22 09:00:00+01', '2026-06-22 09:30:00+01', TRUE),
  ('slot-3002', 'd-2001', '2026-06-22 09:30:00+01', '2026-06-22 10:00:00+01', FALSE),
  ('slot-3003', 'd-2001', '2026-06-22 10:00:00+01', '2026-06-22 10:30:00+01', FALSE),
  ('slot-3004', 'd-2002', '2026-06-23 11:00:00+01', '2026-06-23 11:30:00+01', TRUE),
  ('slot-3005', 'd-2002', '2026-06-23 11:30:00+01', '2026-06-23 12:00:00+01', FALSE),
  ('slot-3006', 'd-2003', '2026-06-24 14:00:00+01', '2026-06-24 14:30:00+01', FALSE),
  ('slot-3007', 'd-2003', '2026-06-24 14:30:00+01', '2026-06-24 15:00:00+01', TRUE),
  ('slot-3008', 'd-2004', '2026-06-25 16:00:00+01', '2026-06-25 16:30:00+01', FALSE),
  ('slot-3009', 'd-2004', '2026-06-25 16:30:00+01', '2026-06-25 17:00:00+01', FALSE),
  ('slot-3010', 'd-2005', '2026-06-26 10:00:00+01', '2026-06-26 10:30:00+01', FALSE),
  ('slot-3011', 'd-2005', '2026-06-26 10:30:00+01', '2026-06-26 11:00:00+01', TRUE),
  ('slot-3012', 'd-2006', '2026-06-27 13:00:00+01', '2026-06-27 13:30:00+01', FALSE),
  ('slot-3013', 'd-2006', '2026-06-27 13:30:00+01', '2026-06-27 14:00:00+01', FALSE),
  ('slot-3014', 'd-2001', '2026-06-29 09:00:00+01', '2026-06-29 09:30:00+01', FALSE),
  ('slot-3015', 'd-2002', '2026-06-30 11:00:00+01', '2026-06-30 11:30:00+01', FALSE),
  ('slot-3016', 'd-2003', '2026-07-01 14:00:00+01', '2026-07-01 14:30:00+01', FALSE);

-- ------------------------------------------------------------
-- APPOINTMENTS  (mix of confirmed / pending / cancelled)
-- ------------------------------------------------------------
INSERT INTO appointments (id, patient_id, slot_id, status, confirmed_by) VALUES
  ('apt-4001', 'p-1001', 'slot-3001', 'confirmed', 'kc-agent1'),
  ('apt-4002', 'p-1002', 'slot-3004', 'confirmed', 'kc-agent2'),
  ('apt-4003', 'p-1004', 'slot-3007', 'pending',   NULL),
  ('apt-4004', 'p-1007', 'slot-3011', 'confirmed', 'kc-agent1'),
  ('apt-4005', 'p-1009', 'slot-3008', 'pending',   NULL),
  ('apt-4006', 'p-1003', 'slot-3013', 'cancelled', 'kc-agent2');

-- ------------------------------------------------------------
-- TICKETS  (AI-generated from patient issues)
-- ------------------------------------------------------------
INSERT INTO tickets (id, patient_id, subject, description, priority, status, assigned_to) VALUES
  ('tkt-5001', 'p-1003', 'Unable to reschedule appointment',
     'Patient tried to move appointment to next week but the slot did not update.',
     'medium', 'open', NULL),
  ('tkt-5002', 'p-1004', 'Prescription refill request',
     'Patient requests a refill for post-surgery pain medication.',
     'high', 'in_progress', 'kc-agent1'),
  ('tkt-5003', 'p-1005', 'Inhaler dosage question',
     'Patient asking how often the inhaler can be used per day.',
     'low', 'resolved', 'kc-agent2'),
  ('tkt-5004', 'p-1008', 'Physiotherapy referral delay',
     'Patient has not received the physiotherapy referral letter yet.',
     'medium', 'open', NULL),
  ('tkt-5005', 'p-1010', 'Counselling appointment request',
     'Patient would like to book an urgent counselling session.',
     'high', 'in_progress', 'kc-agent2'),
  ('tkt-5006', 'p-1011', 'Repeat prescription not ready',
     'Patient reports the pharmacy says the repeat prescription was not sent.',
     'medium', 'open', NULL),
  ('tkt-5007', 'p-1012', 'Blood test results enquiry',
     'Patient asking when vitamin D blood test results will be available.',
     'low', 'resolved', 'kc-agent1');

-- ------------------------------------------------------------
-- AUDIT LOG  (sample trail)
-- ------------------------------------------------------------
INSERT INTO audit_log (actor_id, actor_role, action, entity_type, entity_id, details) VALUES
  ('kc-emily',  'patient', 'create_appointment',  'appointment', 'apt-4001', '{"slot_id": "slot-3001"}'),
  ('kc-agent1', 'agent',   'confirm_appointment',  'appointment', 'apt-4001', '{"confirmed": true}'),
  ('kc-james',  'patient', 'create_appointment',  'appointment', 'apt-4002', '{"slot_id": "slot-3004"}'),
  ('kc-agent2', 'agent',   'confirm_appointment',  'appointment', 'apt-4002', '{"confirmed": true}'),
  (NULL,        'system',  'create_ticket',        'ticket',      'tkt-5001', '{"source": "ai_agent", "priority": "medium"}'),
  ('kc-agent2', 'agent',   'resolve_ticket',       'ticket',      'tkt-5003', '{"resolution": "answered dosage query"}'),
  ('kc-admin',  'admin',   'view_patient',         'patient',     'p-1004',   '{"unmasked": true, "reason": "compliance_review"}'),
  ('kc-agent2', 'agent',   'cancel_appointment',   'appointment', 'apt-4006', '{"reason": "patient_request"}');