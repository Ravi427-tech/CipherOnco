import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../../..")))

from backend.app.db.database import get_connection, init_db

def seed_database():
    init_db()
    conn = get_connection()
    cursor = conn.cursor()

    # Clear existing data for clean seed
    cursor.execute("DELETE FROM appointments")
    cursor.execute("DELETE FROM scans")
    cursor.execute("DELETE FROM treatments")
    cursor.execute("DELETE FROM symptoms")
    cursor.execute("DELETE FROM patients")
    cursor.execute("DELETE FROM doctors")

    # 1. Doctors
    doctors_data = [
        ("DOC_001", "Dr. Sarah Jenkins, MD", "Radiation Oncologist", "City General Hospital - Cancer Center", "+1 (555) 234-5678"),
        ("DOC_002", "Dr. Marcus Brody, MD", "Surgical Oncologist", "Memorial Sloan Oncology Institute", "+1 (555) 345-6789"),
        ("DOC_003", "Dr. Elena Rostova, MD", "Medical Oncologist", "City General Hospital - Cancer Center", "+1 (555) 456-7890")
    ]
    cursor.executemany("INSERT INTO doctors VALUES (?, ?, ?, ?, ?)", doctors_data)

    # 2. Patients (Realistic oncology cases)
    patients_data = [
        (
            "PT-9981",
            "Ram",
            "54",
            "Female",
            "+1 (555) 019-2834",
            "David Vance (Spouse): +1 (555) 019-2835",
            "A+",
            "Penicillin, Sulfa drugs",
            "Hypertension (controlled with Lisinopril), Mild Asthma",
            "Maternal aunt diagnosed with breast cancer at age 62",
            "High-Grade Glioma / Astrocytoma (Grade III)",
            "Subtotal resection (craniotomy) performed 3 weeks ago",
            "Dexamethasone 4mg daily, Levetiracetam 500mg BID, Omeprazole 20mg",
            "Patient recovering well post-craniotomy. Mild left-sided motor weakness improving with PT. Slated for adjuvant radiation and concurrent temozolomide.",
            "Active"
        ),
        (
            "PT-8824",
            "Yash",
            "62",
            "Male",
            "+1 (555) 492-1102",
            "Grace Chen (Daughter): +1 (555) 492-1103",
            "O+",
            "No known drug allergies (NKDA)",
            "Type 2 Diabetes Mellitus, Hyperlipidemia",
            "Father had colorectal cancer at age 70",
            "Non-Small Cell Lung Carcinoma (NSCLC - Adenocarcinoma)",
            "Diagnostic bronchoscopy and core needle biopsy",
            "Metformin 1000mg BID, Atorvastatin 20mg daily",
            "CT Chest revealed 3.2cm peripheral right upper lobe solitary mass. No distant metastasis on PET-CT. Stereotactic Body Radiotherapy (SBRT) recommended.",
            "Active"
        ),
        (
            "PT-7731",
            "Sophia",
            "48",
            "Female",
            "+1 (555) 883-9941",
            "Carlos Martinez (Brother): +1 (555) 883-9942",
            "B+",
            "Latex",
            "Hypothyroidism (Levothyroxine 75mcg)",
            "Mother diagnosed with ovarian cancer at 58",
            "Invasive Ductal Carcinoma (IDC) - Right Breast",
            "Partial mastectomy (lumpectomy) with sentinel lymph node biopsy",
            "Levothyroxine 75mcg daily, Tamoxifen 20mg daily",
            "Margins negative on surgical pathology. Estrogen receptor (ER) positive, HER2 negative. Hypofractionated whole breast radiotherapy recommended.",
            "Active"
        ),
        (
            "PT-6612",
            "James",
            "59",
            "Male",
            "+1 (555) 771-4433",
            "Linda Wilson (Spouse): +1 (555) 771-4434",
            "AB-",
            "Iodine contrast dye (pre-medication required)",
            "Gastroesophageal Reflux Disease (GERD)",
            "No significant oncology history",
            "Pulmonary Solitary Nodule - Suspected Primary Malignancy",
            "Under initial diagnostic staging",
            "Pantoprazole 40mg daily",
            "Incidental nodule discovered on routine preoperative chest X-ray. High suspicion for early malignant nodule. Awaiting multidisciplinary tumor board review.",
            "Pending Review"
        )
    ]
    cursor.executemany("INSERT INTO patients (patient_id, full_name, age, gender, contact, emergency_contact, blood_group, allergies, medical_history, family_history, diagnosis_history, previous_treatments, medications, doctor_notes, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", patients_data)

    # 3. Appointments
    appointments_data = [
        ("APT-101", "PT-9981", "DOC_001", "2026-09-15", "09:30 AM", "Radiation Therapy Session 1", "Scheduled", "First VMAT fraction delivery and positioning check"),
        ("APT-102", "PT-9981", "DOC_003", "2026-09-22", "02:00 PM", "Medical Oncology Consultation", "Scheduled", "Blood count check for concurrent Temozolomide"),
        ("APT-103", "PT-8824", "DOC_001", "2026-09-16", "11:00 AM", "SBRT Radiation Simulation", "Scheduled", "4D-CT simulation with vacuum cradle immobilization"),
        ("APT-104", "PT-7731", "DOC_001", "2026-09-18", "10:15 AM", "Whole Breast Radiation Planning Review", "Scheduled", "Verify deep inspiration breath hold (DIBH) cardiac sparing"),
        ("APT-105", "PT-6612", "DOC_002", "2026-09-17", "03:30 PM", "Thoracic Surgery Consultation", "Scheduled", "Evaluate biopsy vs surgical wedge resection")
    ]
    cursor.executemany("INSERT INTO appointments VALUES (?, ?, ?, ?, ?, ?, ?, ?)", appointments_data)

    # 4. Treatments
    treatments_data = [
        ("TRT-101", "PT-9981", "Radiation & Chemotherapy", "VMAT (Volumetric Modulated Arc Therapy)", 60.0, 30, "30 sessions (2.0 Gy/day, Mon-Fri over 6 weeks)", "Definitive Curative Radiotherapy with Concurrent Temozolomide", "Approved", "Target volume verified. Steep gradient protects optic chiasm (<54 Gy) and brainstem (<54 Gy)."),
        ("TRT-102", "PT-8824", "Stereotactic Ablative Radiotherapy", "SBRT / 4D-VMAT", 54.0, 3, "3 fractions of 18 Gy every other day", "Curative Hypofractionated Ablative Radiotherapy", "Approved", "Right upper lobe peripheral tumor. Verified chest wall and spinal cord constraints."),
        ("TRT-103", "PT-7731", "Adjuvant Radiation Therapy", "Hypofractionated Whole Breast VMAT (Tangential)", 40.05, 15, "15 fractions of 2.67 Gy, 5 days/week for 3 weeks", "Adjuvant Post-Lumpectomy Radiotherapy", "Approved", "Deep inspiration breath hold (DIBH) utilized to ensure mean heart dose < 1.8 Gy.")
    ]
    cursor.executemany("INSERT INTO treatments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)", treatments_data)

    # 5. Symptoms
    symptoms_data = [
        ("SYM-101", "PT-9981", "Headache", 4, "Mild tension headache in early morning, relieves with hydration", "Mild", "Maintain scheduled hydration; continue prescribed Dexamethasone as directed.", 0),
        ("SYM-102", "PT-9981", "Fatigue", 5, "General afternoon lethargy after physical therapy", "Moderate", "Recommend 20-minute restorative nap and balanced protein snack.", 0),
        ("SYM-103", "PT-8824", "Mild Cough", 3, "Dry cough mostly at night, no hemoptysis", "Low", "Use bedside humidifier and stay well-hydrated.", 0),
        ("SYM-104", "PT-7731", "Skin Redness", 3, "Mild erythema on treated breast quadrant", "Low", "Apply pure aloe vera gel post-session; wear soft cotton clothing.", 0)
    ]
    cursor.executemany("INSERT INTO symptoms VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, ?, ?, ?, ?)", symptoms_data)

    conn.commit()
    conn.close()
    print("CareAI Oncology Database Seeded Successfully with 4 realistic patient cases!")

if __name__ == "__main__":
    seed_database()
