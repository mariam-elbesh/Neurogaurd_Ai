-- =======================================================
-- 1. جدول المرضى (Patients)
-- =======================================================
CREATE TABLE IF NOT EXISTS Patients (
    patient_id SERIAL PRIMARY KEY,
    -- بيانات تسجيل الدخول والمصادقة
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    
    -- بيانات الاستمارة الطبية الأساسية (Medical Sign-Up Fields)
    full_name VARCHAR(150) NOT NULL,
    national_id VARCHAR(50) UNIQUE,
    phone_number VARCHAR(20) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(10) CHECK (gender IN ('Male', 'Female', 'Other')),
    blood_group VARCHAR(5) CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    emergency_contact_name VARCHAR(150),
    emergency_contact_phone VARCHAR(20),
    address TEXT,
    
    -- التاريخ الطبي والحساسيات
    chronic_diseases TEXT,             -- مثل: سكري، ضغط، صرع
    allergies TEXT,                    -- مثل: بنسلين، أطعمة معينة
    
    -- تفضيلات واجهة المستخدم (UI Preferences)
    ui_theme VARCHAR(10) DEFAULT 'light' CHECK (ui_theme IN ('light', 'dark', 'system')),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- إنشاء Index لتسريع عملية تسجيل الدخول بالبريد الإلكتروني
CREATE INDEX If NOT EXISTS idx_patients_email ON Patients(email);


-- =======================================================
-- 2. جدول الأطباء (Doctors)
-- =======================================================
CREATE TABLE If NOT EXISTS Doctors (
    doctor_id SERIAL PRIMARY KEY,
    -- بيانات الدخول والمصادقة
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    
    -- البيانات المهنية والشخصية
    full_name VARCHAR(150) NOT NULL,
    specialization VARCHAR(100) NOT NULL, -- مثل: Neurology, Cardiology, General Practice
    sub_specialty VARCHAR(100),           -- تخصص دقيق: Stroke, Epilepsy
    license_number VARCHAR(50) NOT NULL UNIQUE,
    phone_number VARCHAR(20) NOT NULL,
    years_of_experience INT DEFAULT 0,
    department VARCHAR(100),
    consultation_fee DECIMAL(10, 2) DEFAULT 0.00,
    
    -- تفضيلات الواجهة وحالة الطبيب
    ui_theme VARCHAR(10) DEFAULT 'dark' CHECK (ui_theme IN ('light', 'dark', 'system')),
    is_available BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX If NOT EXISTS idx_doctors_email ON Doctors(email);
CREATE INDEX If NOT EXISTS idx_doctors_specialization ON Doctors(specialization);


-- =======================================================
-- 3. جدول الربط بين المرضى والأطباء (Patient_Doctor)
-- علاقة Many-to-Many مع حقول وصفية للمتابعة الطبية
-- =======================================================
CREATE TABLE IF NOT EXISTS Patient_Doctor (
    assignment_id SERIAL PRIMARY KEY,
    patient_id INT NOT NULL,
    doctor_id INT NOT NULL,
    
    -- تفاصيل المتابعة
    relationship_status VARCHAR(20) DEFAULT 'active' 
        CHECK (relationship_status IN ('active', 'completed', 'referred', 'cancelled')),
    follow_up_reason VARCHAR(255),      -- سبب المتابعة (مثال: متابعة سكتة دماغية، فحص دوري)
    assigned_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_consultation_date TIMESTAMP,
    clinical_notes TEXT,
    
    -- قيود المفاتيح الأجنبية والفرادة
    CONSTRAINT fk_patient FOREIGN KEY (patient_id) 
        REFERENCES Patients(patient_id) ON DELETE CASCADE,
    CONSTRAINT fk_doctor FOREIGN KEY (doctor_id) 
        REFERENCES Doctors(doctor_id) ON DELETE RESTRICT,
    CONSTRAINT uq_patient_doctor UNIQUE (patient_id, doctor_id)
);

CREATE INDEX IF NOT EXISTS idx_pd_patient ON Patient_Doctor(patient_id);
CREATE INDEX IF NOT EXISTS idx_pd_doctor ON Patient_Doctor(doctor_id);


-- =======================================================
-- 4. جدول إدارة الـ (Epics / Features) للتطوير بمستويات 12, 13, 14
-- =======================================================
CREATE TABLE IF NOT EXISTS System_Features_Epics (
    feature_id SERIAL PRIMARY KEY,
    epic_code VARCHAR(50) NOT NULL,     -- كود الملحمة (e.g. EPIC-12-CORE, EPIC-13-AI)
    title VARCHAR(200) NOT NULL,
    description TEXT,
    
    -- المستويات المطلوبة لتصنيف المهام البرمجية والهندسية
    level_tier INT NOT NULL CHECK (level_tier IN (12, 13, 14)), 
    -- 12: Core Foundations & Auth
    -- 13: Advanced Medical & Diagnosis Logic
    -- 14: Predictive AI, Analytics & Clinical Decision Support
    
    status VARCHAR(20) DEFAULT 'in_progress' 
        CHECK (status IN ('backlog', 'in_progress', 'testing', 'released', 'deprecated')),
    theme_support BOOLEAN DEFAULT TRUE, -- هل الميزة تدعم Dark/Light Mode
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);