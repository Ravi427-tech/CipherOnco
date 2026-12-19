import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.agents.treatment_agent import treatment_agent
from backend.app.api.v1 import treatments as treatments_api
from backend.app.core.auth import get_current_account
from backend.app.db.database import get_connection, init_db


class TreatmentAdviceSlipTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_patch = patch(
            "backend.app.db.database.DB_PATH",
            os.path.join(self.temp_dir.name, "treatment-slip-tests.db"),
        )
        self.database_patch.start()
        init_db()
        connection = get_connection()
        try:
            connection.execute(
                """
                INSERT INTO patients (patient_id, full_name, age, gender)
                VALUES ('PT-SLIP-TEST', 'Slip Test Patient', '50', 'Unknown')
                """
            )
            connection.commit()
        finally:
            connection.close()

        self.app = FastAPI()
        self.app.include_router(treatments_api.router, prefix="/api/v1")
        self.app.dependency_overrides[get_current_account] = lambda: {
            "sub": "PT-SLIP-TEST",
            "role": "patient",
        }
        self.client = TestClient(self.app)

    def tearDown(self):
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def test_patient_receives_approved_advice_but_not_internal_doctor_notes(self):
        plan = treatment_agent.generate_plan("PT-SLIP-TEST")
        draft = treatment_agent.save_plan_draft(
            plan["treatment_id"],
            {
                "plan_type": "Clinician-authored care plan",
                "technique": "Clinician specified technique",
                "total_dose_gy": 45,
                "fractions": 25,
                "schedule": "Once daily, Monday to Friday",
                "intent": "Clinician specified intent",
                "doctor_notes": "Internal QA: verify plan constraints.",
                "patient_instructions": "Attend the scheduled appointments and contact the care team with concerns.",
            },
        )
        self.assertEqual(draft["patient_instructions"], "Attend the scheduled appointments and contact the care team with concerns.")
        treatment_agent.update_plan_status(plan["treatment_id"], "Approved", "Internal QA: verify plan constraints.")

        response = self.client.get("/api/v1/treatments/PT-SLIP-TEST")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["patient_instructions"], "Attend the scheduled appointments and contact the care team with concerns.")
        self.assertNotIn("doctor_notes", response.json())

    def test_patient_cannot_fetch_a_pending_treatment_draft(self):
        treatment_agent.generate_plan("PT-SLIP-TEST")

        response = self.client.get("/api/v1/treatments/PT-SLIP-TEST")

        self.assertEqual(response.status_code, 404)

    def test_patient_cannot_fetch_another_patients_treatment(self):
        response = self.client.get("/api/v1/treatments/OTHER-PATIENT")

        self.assertEqual(response.status_code, 403)

    def test_patient_keeps_latest_approved_slip_while_doctor_has_a_new_draft(self):
        approved = treatment_agent.generate_plan("PT-SLIP-TEST")
        treatment_agent.save_plan_draft(
            approved["treatment_id"],
            {
                "plan_type": "Approved care plan",
                "technique": "Clinician specified technique",
                "total_dose_gy": 45,
                "fractions": 25,
                "schedule": "Once daily, Monday to Friday",
                "intent": "Clinician specified intent",
                "doctor_notes": "Internal QA notes.",
                "patient_instructions": "Follow the approved appointment schedule.",
            },
        )
        treatment_agent.update_plan_status(approved["treatment_id"], "Approved")
        treatment_agent.generate_plan("PT-SLIP-TEST")

        response = self.client.get("/api/v1/treatments/PT-SLIP-TEST")

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["treatment_id"], approved["treatment_id"])
        self.assertEqual(response.json()["patient_instructions"], "Follow the approved appointment schedule.")


if __name__ == "__main__":
    unittest.main()
