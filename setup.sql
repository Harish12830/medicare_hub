CREATE DATABASE IF NOT EXISTS medicare_hub;
USE medicare_hub;

-- ── Appointments Table ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS appointments (
    id               VARCHAR(20)  PRIMARY KEY,
    patient_name     VARCHAR(100) NOT NULL,
    patient_email    VARCHAR(150) DEFAULT NULL,
    doctor_name      VARCHAR(100) NOT NULL,
    appointment_date DATE         NOT NULL,
    appointment_time VARCHAR(20)  NOT NULL,
    status           ENUM('Pending','Approved','Rejected','Cancelled','Emergency_Override') DEFAULT 'Pending',
    appointment_type ENUM('Normal','Emergency') DEFAULT 'Normal',
    override_message TEXT,
    rescheduled_time VARCHAR(20)  DEFAULT NULL,
    created_at       TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_doctor_date (doctor_name, appointment_date),
    INDEX idx_patient     (patient_name),
    INDEX idx_status      (status)
);

-- ── Doctors Table ─────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS doctors (
    id              INT          AUTO_INCREMENT PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    specialization  VARCHAR(100) NOT NULL,
    sub_title       VARCHAR(150) DEFAULT NULL,
    avatar          VARCHAR(10)  DEFAULT '👨‍⚕️',
    created_at      TIMESTAMP    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_spec (specialization)
);

INSERT IGNORE INTO doctors (name, specialization, sub_title, avatar) VALUES
('Dr. Sarah Connor',  'Cardiology',    'Senior Cardiologist',       '👨‍⚕️'),
('Dr. James Smith',   'Cardiology',    'Interventional Specialist',  '👨‍⚕️'),
('Dr. Alan Grant',    'Neurology',     'Neurosurgeon',              '👨‍⚕️'),
('Dr. Ellie Sattler', 'Neurology',     'Cognitive Specialist',      '👩‍⚕️'),
('Dr. Ian Malcolm',   'Orthopedics',   'Bone Surgeon',              '👨‍⚕️'),
('Dr. John Hammond',  'Pediatrics',    'Child Care',                '👨‍⚕️'),
('Dr. Henry Wu',      'Ophthalmology', 'Eye Surgeon',               '👨‍⚕️');

-- ── Users Table ───────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS users (
    id          INT          AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    email       VARCHAR(150) NOT NULL UNIQUE,
    password    VARCHAR(255) NOT NULL,
    role        ENUM('patient','doctor','admin') NOT NULL DEFAULT 'patient',
    doctor_name VARCHAR(100) DEFAULT NULL,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_email (email),
    INDEX idx_role  (role)
);

INSERT IGNORE INTO users (name, email, password, role, doctor_name) VALUES
-- Admin
('Admin',            'admin@medicarehub.com',   'admin123',  'admin',  NULL),
-- Doctors
('Dr. Sarah Connor', 'sarah@medicarehub.com',   'doctor123', 'doctor', 'Dr. Sarah Connor'),
('Dr. James Smith',  'james@medicarehub.com',   'doctor123', 'doctor', 'Dr. James Smith'),
('Dr. Alan Grant',   'alan@medicarehub.com',    'doctor123', 'doctor', 'Dr. Alan Grant'),
('Dr. Ellie Sattler','ellie@medicarehub.com',   'doctor123', 'doctor', 'Dr. Ellie Sattler'),
('Dr. Ian Malcolm',  'ian@medicarehub.com',     'doctor123', 'doctor', 'Dr. Ian Malcolm'),
('Dr. John Hammond', 'hammond@medicarehub.com', 'doctor123', 'doctor', 'Dr. John Hammond'),
('Dr. Henry Wu',     'wu@medicarehub.com',      'doctor123', 'doctor', 'Dr. Henry Wu');