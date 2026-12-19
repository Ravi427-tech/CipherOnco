import sqlite3
import os
from datetime import datetime
import psycopg
from backend.app.core.config import settings

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../careai_oncology.db"))
MIGRATABLE_TABLES = (
    "patients",
    "doctors",
    "appointments",
    "scans",
    "treatments",
    "symptoms",
    "reports",
    "chat_history",
    "users",
    "audit_logs",
    "access_sessions",
    "external_integrations",
    "federated_sites",
    "federated_rounds",
    "federated_updates",
    "federated_models",
    "federated_experiments",
)
TIMESTAMP_COLUMNS = {
    "created_at", "upload_date", "updated_at", "log_date", "generated_at",
    "timestamp", "revoked_at", "last_heartbeat", "reviewed_at", "last_seen_at",
    "completed_at", "received_at",
}
DATABASE_ERRORS = (sqlite3.Error, psycopg.Error)


class _HybridRow(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class _PostgresCursor:
    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, query, params=None):
        query = query.replace("?", "%s")
        if params is None:
            self._cursor.execute(query)
        else:
            self._cursor.execute(query, params)
        return self

    def executemany(self, query, params_seq):
        self._cursor.executemany(query.replace("?", "%s"), params_seq)
        return self

    def fetchone(self):
        row = self._cursor.fetchone()
        return _HybridRow(row) if row is not None else None

    def fetchall(self):
        return [_HybridRow(row) for row in self._cursor.fetchall()]

    @property
    def rowcount(self):
        return self._cursor.rowcount


class _PostgresConnection:
    def __init__(self, connection):
        self._connection = connection

    def cursor(self):
        return _PostgresCursor(self._connection.cursor(row_factory=psycopg.rows.dict_row))

    def execute(self, query, params=None):
        return self.cursor().execute(query, params)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def is_postgres() -> bool:
    return bool(settings.DATABASE_URL.strip())


def get_connection():
    if is_postgres():
        try:
            connection = psycopg.connect(settings.DATABASE_URL.strip(), connect_timeout=5)
        except psycopg.Error as error:
            raise RuntimeError(
                "Could not connect to PostgreSQL. Check DATABASE_URL and ensure the database and role exist."
            ) from error
        return _PostgresConnection(connection)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _migrate_sqlite_data_once(conn) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS app_migrations (
            migration_key TEXT PRIMARY KEY,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    if conn.execute(
        "SELECT 1 FROM app_migrations WHERE migration_key = ?",
        ("sqlite-to-postgres-v2",),
    ).fetchone():
        return
    if not os.path.exists(DB_PATH):
        conn.execute(
            "INSERT INTO app_migrations (migration_key) VALUES (?)",
            ("sqlite-to-postgres-v2",),
        )
        conn.commit()
        return

    source = sqlite3.connect(DB_PATH)
    source.row_factory = sqlite3.Row
    try:
        source_tables = {
            row["name"] for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        for table in MIGRATABLE_TABLES:
            if table not in source_tables:
                continue
            source_rows = source.execute(f"SELECT * FROM {table}").fetchall()
            if not source_rows:
                continue
            columns = list(source_rows[0].keys())
            placeholders = ", ".join(["?"] * len(columns))
            column_sql = ", ".join(columns)
            insert_sql = (
                f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders}) "
                "ON CONFLICT DO NOTHING"
            )
            converted_rows = []
            for row in source_rows:
                values = []
                for column in columns:
                    value = row[column]
                    if isinstance(value, str) and column in TIMESTAMP_COLUMNS:
                        try:
                            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
                        except ValueError as error:
                            raise ValueError(
                                f"Cannot migrate invalid timestamp in {table}.{column}."
                            ) from error
                    values.append(value)
                converted_rows.append(values)
            conn.cursor().executemany(insert_sql, converted_rows)
        conn.execute(
            "INSERT INTO app_migrations (migration_key) VALUES (?)",
            ("sqlite-to-postgres-v2",),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        source.close()

def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Patients Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        patient_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        age TEXT NOT NULL,
        gender TEXT NOT NULL,
        contact TEXT,
        emergency_contact TEXT,
        blood_group TEXT,
        allergies TEXT,
        medical_history TEXT,
        family_history TEXT,
        diagnosis_history TEXT,
        previous_treatments TEXT,
        medications TEXT,
        doctor_notes TEXT,
        status TEXT DEFAULT 'Active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 2. Doctors Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        doctor_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        specialty TEXT NOT NULL,
        hospital TEXT NOT NULL,
        contact TEXT
    )
    """)

    # 3. Appointments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        appointment_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        doctor_id TEXT NOT NULL,
        appointment_date TEXT NOT NULL,
        appointment_time TEXT NOT NULL,
        appointment_type TEXT NOT NULL,
        status TEXT DEFAULT 'Scheduled',
        notes TEXT,
        FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    )
    """)

    # 4. Scans Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS scans (
        scan_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        scan_type TEXT NOT NULL,
        file_name TEXT NOT NULL,
        file_format TEXT NOT NULL,
        diagnosis TEXT NOT NULL,
        stage TEXT,
        confidence REAL,
        risk_level TEXT,
        federated_label TEXT,
        federated_label_confirmed_at TIMESTAMP,
        upload_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        segmentation_mask_b64 TEXT,
        highlight_b64 TEXT,
        raw_scan_b64 TEXT,
        FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    )
    """)
    if is_postgres():
        cursor.execute("ALTER TABLE scans ADD COLUMN IF NOT EXISTS raw_scan_b64 TEXT")
        cursor.execute("ALTER TABLE scans ADD COLUMN IF NOT EXISTS federated_label TEXT")
        cursor.execute("ALTER TABLE scans ADD COLUMN IF NOT EXISTS federated_label_confirmed_at TIMESTAMP")
    else:
        scan_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(scans)").fetchall()}
        if "raw_scan_b64" not in scan_columns:
            cursor.execute("ALTER TABLE scans ADD COLUMN raw_scan_b64 TEXT")
        if "federated_label" not in scan_columns:
            cursor.execute("ALTER TABLE scans ADD COLUMN federated_label TEXT")
        if "federated_label_confirmed_at" not in scan_columns:
            cursor.execute("ALTER TABLE scans ADD COLUMN federated_label_confirmed_at TIMESTAMP")

    # 5. Treatments Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS treatments (
        treatment_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        plan_type TEXT NOT NULL,
        technique TEXT NOT NULL,
        total_dose_gy REAL,
        fractions INTEGER,
        schedule TEXT,
        intent TEXT,
        status TEXT DEFAULT 'Pending Review',
        doctor_notes TEXT,
        patient_instructions TEXT NOT NULL DEFAULT '',
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    )
    """)
    if is_postgres():
        cursor.execute("ALTER TABLE treatments ADD COLUMN IF NOT EXISTS patient_instructions TEXT NOT NULL DEFAULT ''")
    else:
        treatment_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(treatments)").fetchall()}
        if "patient_instructions" not in treatment_columns:
            cursor.execute("ALTER TABLE treatments ADD COLUMN patient_instructions TEXT NOT NULL DEFAULT ''")

    # 6. Symptoms Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS symptoms (
        symptom_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        symptom_name TEXT NOT NULL,
        severity_scale INTEGER NOT NULL,
        log_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        ai_risk TEXT,
        ai_recommendation TEXT,
        alert_doctor INTEGER DEFAULT 0,
        FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    )
    """)
    if is_postgres():
        cursor.execute("ALTER TABLE symptoms ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMP")
        cursor.execute("ALTER TABLE symptoms ADD COLUMN IF NOT EXISTS reviewed_by TEXT")
    else:
        symptom_columns = {row["name"] for row in cursor.execute("PRAGMA table_info(symptoms)").fetchall()}
        if "reviewed_at" not in symptom_columns:
            cursor.execute("ALTER TABLE symptoms ADD COLUMN reviewed_at TIMESTAMP")
        if "reviewed_by" not in symptom_columns:
            cursor.execute("ALTER TABLE symptoms ADD COLUMN reviewed_by TEXT")

    # 7. Reports Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reports (
        report_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        report_type TEXT NOT NULL,
        generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        pdf_path TEXT,
        fhir_json TEXT,
        FOREIGN KEY (patient_id) REFERENCES patients (patient_id)
    )
    """)

    # 8. Chat History Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chat_history (
        message_id TEXT PRIMARY KEY,
        patient_id TEXT NOT NULL,
        portal_type TEXT NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 9. System Users & Roles Table (Admin, Doctor, Patient)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id TEXT PRIMARY KEY,
        username TEXT UNIQUE NOT NULL,
        role TEXT NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT,
        department TEXT,
        is_active INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 10. Security & Audit Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        log_id TEXT PRIMARY KEY,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        actor TEXT NOT NULL,
        role TEXT NOT NULL,
        action TEXT NOT NULL,
        resource TEXT NOT NULL,
        patient_id TEXT,
        status TEXT DEFAULT 'SUCCESS',
        ip_address TEXT DEFAULT '127.0.0.1',
        details TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS access_sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        role TEXT NOT NULL,
        expires_at INTEGER NOT NULL,
        revoked_at TIMESTAMP
    )
    """)

    # 11. External Integrations Registry Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS external_integrations (
        service_id TEXT PRIMARY KEY,
        service_name TEXT NOT NULL,
        service_type TEXT NOT NULL,
        endpoint TEXT,
        status TEXT DEFAULT 'Connected',
        last_heartbeat TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        metrics_summary TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS federated_sites (
        site_id TEXT PRIMARY KEY,
        site_name TEXT NOT NULL,
        token_hash TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        is_demo INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        last_seen_at TIMESTAMP
    )
    """)
    if is_postgres():
        cursor.execute(
            "ALTER TABLE federated_sites ADD COLUMN IF NOT EXISTS is_demo INTEGER NOT NULL DEFAULT 0"
        )
    else:
        site_columns = {
            row["name"] for row in cursor.execute("PRAGMA table_info(federated_sites)").fetchall()
        }
        if "is_demo" not in site_columns:
            cursor.execute(
                "ALTER TABLE federated_sites ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0"
            )

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS federated_rounds (
        round_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL,
        mode TEXT NOT NULL DEFAULT 'site_clients',
        status TEXT NOT NULL,
        minimum_sites INTEGER NOT NULL,
        parameter_count INTEGER NOT NULL,
        initial_parameters_json TEXT NOT NULL,
        public_key_n TEXT NOT NULL,
        participating_sites INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP,
        model_version_id TEXT
    )
    """)
    if is_postgres():
        cursor.execute(
            "ALTER TABLE federated_rounds ADD COLUMN IF NOT EXISTS mode TEXT NOT NULL DEFAULT 'site_clients'"
        )
    else:
        round_columns = {
            row["name"] for row in cursor.execute("PRAGMA table_info(federated_rounds)").fetchall()
        }
        if "mode" not in round_columns:
            cursor.execute(
                "ALTER TABLE federated_rounds ADD COLUMN mode TEXT NOT NULL DEFAULT 'site_clients'"
            )

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS federated_updates (
        round_id TEXT NOT NULL,
        site_id TEXT NOT NULL,
        encrypted_parameters TEXT NOT NULL,
        encrypted_example_count TEXT NOT NULL,
        received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (round_id, site_id),
        FOREIGN KEY (round_id) REFERENCES federated_rounds (round_id),
        FOREIGN KEY (site_id) REFERENCES federated_sites (site_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS federated_models (
        model_version_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL,
        round_id TEXT NOT NULL,
        parameters_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (round_id) REFERENCES federated_rounds (round_id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS federated_experiments (
        experiment_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL,
        result_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute(
        """
        DELETE FROM federated_updates
        WHERE round_id IN (
            SELECT round_id FROM federated_rounds WHERE mode = 'synthetic_demo'
        )
        """
    )
    cursor.execute("DELETE FROM federated_sites WHERE is_demo = 1")

    if is_postgres():
        _migrate_sqlite_data_once(conn)

    # Seed Default Users if empty
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            """
            INSERT INTO users (user_id, username, role, full_name, email, department)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("USR-001", "admin", "Admin", "System Administrator", "admin@careai-health.org", "IT & Clinical Systems"),
                ("USR-002", "dr_jenkins", "Doctor", "Dr. Sarah Jenkins, MD, FASTRO", "s.jenkins@careai-health.org", "Radiation Oncology"),
                ("USR-003", "dr_patel", "Doctor", "Dr. Rajiv Patel, MD", "r.patel@careai-health.org", "Medical Oncology"),
                ("USR-004", "patient_jane", "Patient", "Jane Doe", "jane.doe@patientportal.org", "General Oncology"),
            ],
        )

    # Seed Default Integrations if empty
    cursor.execute("SELECT COUNT(*) FROM external_integrations")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            """
            INSERT INTO external_integrations
                (service_id, service_name, service_type, endpoint, status, metrics_summary)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("INT-01", "Hospital SMTP Relay", "Email Service", "smtp://mail.careai-health.org:587", "Connected", "99.98% delivery rate (342 dispatches)"),
                ("INT-02", "Emergency Clinical SMS (Twilio)", "SMS / Notification", "https://api.twilio.com/v1/Messages", "Active", "12 critical triage doctor alerts sent"),
                ("INT-03", "Enterprise DICOM PACS (AWS S3/Azure)", "Cloud Storage", "s3://careai-clinical-pacs-vault", "Connected", "1,420 scans encrypted (AES-256)"),
                ("INT-04", "CareAI Billing & Insurance Gateway", "Payment Gateway", "https://api.stripe.com/v1/invoices", "Ready", "Integrated with Epic/Cerner Claims"),
                ("INT-05", "HL7 FHIR Interoperability API", "Third Party APIs", "https://fhir.careai-health.org/r4", "Compliant", "HL7 FHIR v4.0.1 (US Core 6.1.0)"),
            ],
        )

    # Seed Sample Audit Logs if empty
    cursor.execute("SELECT COUNT(*) FROM audit_logs")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            """
            INSERT INTO audit_logs
                (log_id, actor, role, action, resource, patient_id, status, details)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                ("AUD-1001", "Dr. Sarah Jenkins", "Doctor", "VIEW_EHR", "Patient Demographic Record", "PT-9981", "SUCCESS", "Reviewed clinical staging and allergies"),
                ("AUD-1002", "CareAI Detection Agent", "Agent", "SCAN_INFERENCE", "CT Brain Scan Slice", "PT-9981", "SUCCESS", "Completed CNN inference & SHAP explanation"),
                ("AUD-1003", "Dr. Sarah Jenkins", "Doctor", "APPROVE_TREATMENT", "Radiation Plan (VMAT 60 Gy)", "PT-9981", "SUCCESS", "Clinical plan approved with OAR constraints"),
                ("AUD-1004", "System Administrator", "Admin", "KEY_ROTATION", "Gemini & Groq AI Keys", "SYSTEM", "SUCCESS", "API credentials validated successfully"),
            ],
        )

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("CareAI Oncology Database initialized successfully at:", DB_PATH)
