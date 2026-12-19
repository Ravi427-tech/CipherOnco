import base64
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import numpy as np
from PIL import Image

from backend.app.api.v1 import federated_benchmark as federated_benchmark_api
from backend.app.api.v1 import federated_learning as federated_learning_api
from backend.app.api.v1 import scans as scans_api
from backend.app.api.v1 import system as system_api
from backend.app.agents.site_scan_training import create_local_brain_mri_training_adapter
from backend.app.agents.federated_learning_agent import FederatedLearningAgent
from backend.app.db.database import get_connection, init_db
from federated.benchmark import run_brain_mri_benchmark
from federated.training_client import (
    create_confirmed_scan_training_adapter,
    encrypt_local_parameters,
    run_site_round,
)


class FederatedLearningTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_patch = patch(
            "backend.app.db.database.DB_PATH",
            os.path.join(self.temp_dir.name, "federated-tests.db"),
        )
        self.database_patch.start()
        init_db()
        self.agent = FederatedLearningAgent()
        self.app = FastAPI()
        self.app.include_router(federated_learning_api.router, prefix="/api/v1")
        self.app.include_router(federated_benchmark_api.router, prefix="/api/v1")
        self.app.include_router(scans_api.router, prefix="/api/v1")
        self.app.include_router(system_api.router, prefix="/api/v1")
        all_routes = [
            *federated_learning_api.router.routes,
            *federated_benchmark_api.router.routes,
            *scans_api.router.routes,
            *system_api.router.routes,
        ]
        for route in all_routes:
            route_dependant = getattr(route, "dependant", None)
            if route_dependant is None:
                continue
            for dependency in route_dependant.dependencies:
                if dependency.call is not federated_learning_api.require_federated_site:
                    self.app.dependency_overrides[dependency.call] = lambda: {
                        "role": "doctor",
                        "sub": "doctor-test",
                    }
        self.client = TestClient(self.app)

    def tearDown(self):
        self.database_patch.stop()
        self.temp_dir.cleanup()

    def _create_two_sites(self):
        first = self.agent.create_site("Hospital A")
        second = self.agent.create_site("Hospital B")
        return first, second

    def _png_bytes(self):
        buffer = io.BytesIO()
        Image.fromarray(np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)).save(buffer, format="PNG")
        return buffer.getvalue()

    def _create_patient(self):
        connection = get_connection()
        try:
            connection.execute(
                """
                INSERT INTO patients (patient_id, full_name, age, gender)
                VALUES ('PT-FEDERATED-TEST', 'Federated Test Patient', '50', 'Unknown')
                """
            )
            connection.commit()
        finally:
            connection.close()
        return "PT-FEDERATED-TEST"

    def test_confirmed_scan_label_enters_local_training_queue_only(self):
        image_b64 = base64.b64encode(self._png_bytes()).decode("ascii")
        patient_id = self._create_patient()
        connection = get_connection()
        try:
            connection.execute(
                """
                INSERT INTO scans (
                    scan_id, patient_id, scan_type, file_name, file_format, diagnosis, raw_scan_b64
                ) VALUES (?, ?, 'Brain Tumor', 'scan.png', 'Image (PNG)', 'Glioma', ?)
                """,
                ("SCN-FEDERATED-001", patient_id, image_b64),
            )
            connection.commit()
        finally:
            connection.close()

        response = self.client.put(
            "/api/v1/scans/SCN-FEDERATED-001/federated-label",
            json={"label": "Meningioma"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["eligible_for_site_local_training"])
        self.assertFalse(response.json()["image_shared_with_coordinator"])
        summary = self.client.get("/api/v1/scans/federated-training/summary")
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertEqual(summary.json()["confirmed_label_count"], 1)
        self.assertEqual(summary.json()["needs_label_count"], 0)
        audit = self.client.get("/api/v1/system/audit-logs")

        connection = get_connection()
        try:
            scan = connection.execute(
                "SELECT federated_label, raw_scan_b64 FROM scans WHERE scan_id = ?",
                ("SCN-FEDERATED-001",),
            ).fetchone()
            self.assertEqual(scan["federated_label"], "Meningioma")
            self.assertEqual(scan["raw_scan_b64"], image_b64)
            audit_row = connection.execute(
                """
                SELECT action, resource, details FROM audit_logs
                WHERE action = 'confirm_federated_scan_training_label'
                """
            ).fetchone()
            self.assertEqual(audit_row["resource"], "SCN-FEDERATED-001")
            self.assertEqual(json.loads(audit_row["details"])["confirmed_label"], "Meningioma")
        finally:
            connection.close()
        self.assertEqual(audit.status_code, 200, audit.text)
        self.assertTrue(any(log["action"] == "confirm_federated_scan_training_label" for log in audit.json()))

    def test_confirmed_scan_local_adapter_trains_only_on_loaded_labelled_images(self):
        image_bytes = self._png_bytes()
        records = [
            {"image_bytes": image_bytes, "label": "No Tumor"},
            {"image_bytes": image_bytes, "label": "Glioma"},
            {"image_bytes": image_bytes, "label": "Meningioma"},
        ]
        adapter = create_confirmed_scan_training_adapter(
            lambda: records,
            local_epochs=1,
            minimum_local_examples=3,
        )
        parameters, example_count = adapter("brain_mri_classification", [0.0] * 52)
        self.assertEqual(len(parameters), 52)
        self.assertEqual(example_count, 3)
        self.assertTrue(np.isfinite(parameters).all())

    def test_confirmed_scan_local_adapter_refuses_insufficient_or_unconfirmed_data(self):
        adapter = create_confirmed_scan_training_adapter(
            lambda: [{"image_bytes": self._png_bytes(), "label": "No Tumor"}],
            minimum_local_examples=2,
        )
        with self.assertRaisesRegex(ValueError, "requires at least 2 doctor-confirmed scans"):
            adapter("brain_mri_classification", [0.0] * 52)
        malformed_adapter = create_confirmed_scan_training_adapter(
            lambda: [{"image_bytes": self._png_bytes(), "label": None}],
            minimum_local_examples=1,
        )
        with self.assertRaisesRegex(ValueError, "valid confirmed label"):
            malformed_adapter("brain_mri_classification", [0.0] * 52)

    def test_site_adapter_reads_only_doctor_confirmed_local_scan_rows(self):
        image_b64 = base64.b64encode(self._png_bytes()).decode("ascii")
        patient_id = self._create_patient()
        connection = get_connection()
        try:
            for index in range(20):
                connection.execute(
                    """
                    INSERT INTO scans (
                        scan_id, patient_id, scan_type, file_name, file_format, diagnosis,
                        raw_scan_b64, federated_label
                    ) VALUES (?, ?, 'Brain Tumor', ?, 'Image (PNG)', 'No Tumor', ?, 'No Tumor')
                    """,
                    (f"SCN-LOCAL-{index:03d}", patient_id, f"scan-{index}.png", image_b64),
                )
            connection.execute(
                """
                INSERT INTO scans (
                    scan_id, patient_id, scan_type, file_name, file_format, diagnosis, raw_scan_b64
                ) VALUES (?, ?, 'Brain Tumor', 'unconfirmed.png', 'Image (PNG)', 'Glioma', ?)
                """,
                ("SCN-LOCAL-UNCONFIRMED", patient_id, image_b64),
            )
            connection.commit()
        finally:
            connection.close()

        adapter = create_local_brain_mri_training_adapter(local_epochs=1)
        parameters, example_count = adapter("brain_mri_classification", [0.0] * 52)
        self.assertEqual(example_count, 20)
        self.assertEqual(len(parameters), 52)

    def test_site_credentials_are_hashed_and_revocable(self):
        site = self.agent.create_site("Hospital A")
        self.assertTrue(self.agent.authenticate_site(site["site_id"], site["site_token"]))
        self.assertFalse(self.agent.authenticate_site(site["site_id"], "wrong-token"))

        connection = get_connection()
        try:
            stored_hash = connection.execute(
                "SELECT token_hash FROM federated_sites WHERE site_id = ?",
                (site["site_id"],),
            ).fetchone()["token_hash"]
        finally:
            connection.close()
        self.assertNotEqual(stored_hash, site["site_token"])

        self.agent.set_site_status(site["site_id"], "revoked")
        self.assertFalse(self.agent.authenticate_site(site["site_id"], site["site_token"]))
        rotated = self.agent.rotate_site_token(site["site_id"])
        self.assertFalse(self.agent.authenticate_site(site["site_id"], site["site_token"]))
        self.assertTrue(self.agent.authenticate_site(site["site_id"], rotated["site_token"]))

    def test_fedavg_round_aggregates_encrypted_updates_and_versions_model(self):
        first_site, second_site = self._create_two_sites()
        round_info = self.agent.create_round("treatment_response_prediction", 2, 2)
        first_config = self.agent.get_round_config(round_info["round_id"], first_site["site_id"])
        second_config = self.agent.get_round_config(round_info["round_id"], second_site["site_id"])

        first_update = encrypt_local_parameters(
            first_config["public_key_n"],
            [1.0, 3.0],
            20,
            first_config["minimum_local_examples"],
        )
        second_update = encrypt_local_parameters(
            second_config["public_key_n"],
            [3.0, 5.0],
            40,
            second_config["minimum_local_examples"],
        )

        pending = self.agent.submit_encrypted_update(
            round_info["round_id"],
            first_site["site_id"],
            first_update["encrypted_parameters"],
            first_update["encrypted_example_count"],
        )
        self.assertEqual(pending["status"], "collecting")
        self.assertEqual(pending["participating_sites"], 1)

        connection = get_connection()
        try:
            stored_update = connection.execute(
                "SELECT encrypted_parameters FROM federated_updates WHERE round_id = ? AND site_id = ?",
                (round_info["round_id"], first_site["site_id"]),
            ).fetchone()["encrypted_parameters"]
        finally:
            connection.close()
        self.assertNotIn('"1.0"', stored_update)

        completed = self.agent.submit_encrypted_update(
            round_info["round_id"],
            second_site["site_id"],
            second_update["encrypted_parameters"],
            second_update["encrypted_example_count"],
        )
        self.assertEqual(completed["status"], "completed")
        self.assertEqual(completed["participating_sites"], 2)

        connection = get_connection()
        try:
            row = connection.execute(
                "SELECT parameters_json FROM federated_models WHERE model_version_id = ?",
                (completed["model_version_id"],),
            ).fetchone()
        finally:
            connection.close()
        parameters = json.loads(row["parameters_json"])
        self.assertAlmostEqual(parameters[0], 7 / 3, places=7)
        self.assertAlmostEqual(parameters[1], 13 / 3, places=7)

    def test_duplicate_site_update_is_rejected(self):
        first_site, second_site = self._create_two_sites()
        round_info = self.agent.create_round("brain_mri_classification", 1, 2)
        config = self.agent.get_round_config(round_info["round_id"], first_site["site_id"])
        update = encrypt_local_parameters(
            config["public_key_n"],
            [0.5],
            20,
            config["minimum_local_examples"],
        )
        self.agent.submit_encrypted_update(
            round_info["round_id"],
            first_site["site_id"],
            update["encrypted_parameters"],
            update["encrypted_example_count"],
        )
        with self.assertRaisesRegex(ValueError, "already submitted"):
            self.agent.submit_encrypted_update(
                round_info["round_id"],
                first_site["site_id"],
                update["encrypted_parameters"],
                update["encrypted_example_count"],
            )
        self.assertTrue(self.agent.authenticate_site(second_site["site_id"], second_site["site_token"]))

    def test_round_requires_two_sites_and_matching_model_shape(self):
        self.agent.create_site("Hospital A")
        with self.assertRaisesRegex(ValueError, "Enroll enough active sites"):
            self.agent.create_round("brain_tumor_segmentation", 2, 2)

        first_site, second_site = self._create_two_sites()
        round_info = self.agent.create_round("brain_tumor_segmentation", 2, 2)
        config = self.agent.get_round_config(round_info["round_id"], first_site["site_id"])
        update = encrypt_local_parameters(
            config["public_key_n"],
            [0.1, 0.2],
            20,
            config["minimum_local_examples"],
        )
        self.agent.submit_encrypted_update(
            round_info["round_id"],
            first_site["site_id"],
            update["encrypted_parameters"],
            update["encrypted_example_count"],
        )
        update = encrypt_local_parameters(
            config["public_key_n"],
            [0.3, 0.4],
            20,
            config["minimum_local_examples"],
        )
        self.agent.submit_encrypted_update(
            round_info["round_id"],
            second_site["site_id"],
            update["encrypted_parameters"],
            update["encrypted_example_count"],
        )
        with self.assertRaisesRegex(ValueError, "match the latest model version"):
            self.agent.create_round("brain_tumor_segmentation", 3, 2)

    def test_interrupted_round_is_failed_after_coordinator_restart(self):
        self._create_two_sites()
        round_info = self.agent.create_round("brain_mri_classification", 2, 2)
        restarted_agent = FederatedLearningAgent()
        with self.assertRaisesRegex(ValueError, "cannot resume after a coordinator restart"):
            restarted_agent.get_round_config(round_info["round_id"], "SITE-UNKNOWN")
        self.assertEqual(self.agent.list_rounds()[0]["status"], "failed")

    def test_synthetic_demo_completes_without_enrolling_real_sites(self):
        result = self.agent.run_synthetic_example("brain_mri_classification", 52)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["mode"], "synthetic_demo")
        self.assertTrue(result["synthetic_only"])
        self.assertFalse(result["model_parameters_returned"])
        self.assertEqual(result["participating_sites"], 2)
        self.assertEqual(result["round_count"], 3)
        self.assertEqual(result["parameter_count"], 52)
        self.assertEqual(len(result["round_metrics"]), 3)
        self.assertEqual(len(result["synthetic_training_sites"]), 2)
        self.assertEqual(result["held_out_site"]["synthetic_examples"], 240)
        self.assertTrue(0 <= result["held_out_metrics"]["accuracy"] <= 1)
        self.assertTrue(0 <= result["held_out_metrics"]["macro_f1"] <= 1)
        self.assertIn("same application process", result["notice"])
        self.assertEqual(self.agent.list_sites(), [])
        demo_rounds = [round_ for round_ in self.agent.list_rounds() if round_["mode"] == "synthetic_demo"]
        self.assertEqual(len(demo_rounds), 3)
        self.assertTrue(all(round_["status"] == "completed" for round_ in demo_rounds))
        with self.assertRaisesRegex(ValueError, "Enroll enough active sites"):
            self.agent.create_round("brain_tumor_segmentation", 2, 2)
        connection = get_connection()
        try:
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM federated_updates").fetchone()[0],
                0,
            )
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM federated_sites WHERE is_demo = 1").fetchone()[0],
                0,
            )
        finally:
            connection.close()

    def test_synthetic_training_demo_is_limited_to_implemented_task_and_architecture(self):
        with self.assertRaisesRegex(ValueError, "supports brain MRI classification only"):
            self.agent.run_synthetic_example("brain_tumor_segmentation", 52)
        with self.assertRaisesRegex(ValueError, "requires exactly 52 parameters"):
            self.agent.run_synthetic_example("brain_mri_classification", 8)

    def test_site_client_requires_https(self):
        with self.assertRaisesRegex(ValueError, "require an HTTPS"):
            run_site_round("http://coordinator.test/api/v1/federated-learning", "FLR-test", "site", "token", lambda *_: ([1.0], 20))

    def test_http_api_enforces_site_auth_and_completes_encrypted_round(self):
        self.assertEqual(self.client.get("/api/v1/federated-learning/tasks").status_code, 200)
        first_site = self.client.post(
            "/api/v1/federated-learning/sites",
            json={"site_name": "Hospital A"},
        ).json()
        second_site = self.client.post(
            "/api/v1/federated-learning/sites",
            json={"site_name": "Hospital B"},
        ).json()
        round_info = self.client.post(
            "/api/v1/federated-learning/rounds",
            json={
                "task_id": "brain_mri_classification",
                "parameter_count": 2,
                "minimum_sites": 2,
            },
        ).json()

        anonymous = self.client.get(
            f"/api/v1/federated-learning/rounds/{round_info['round_id']}/config"
        )
        self.assertEqual(anonymous.status_code, 401)

        first_headers = {
            "X-FL-Site-ID": first_site["site_id"],
            "X-FL-Site-Token": first_site["site_token"],
        }
        config = self.client.get(
            f"/api/v1/federated-learning/rounds/{round_info['round_id']}/config",
            headers=first_headers,
        ).json()
        first_update = encrypt_local_parameters(
            config["public_key_n"],
            [0.25, 0.75],
            20,
            config["minimum_local_examples"],
        )
        first_result = self.client.post(
            f"/api/v1/federated-learning/rounds/{round_info['round_id']}/updates",
            headers=first_headers,
            json=first_update,
        )
        self.assertEqual(first_result.status_code, 200, first_result.text)
        self.assertEqual(first_result.json()["status"], "collecting")

        second_headers = {
            "X-FL-Site-ID": second_site["site_id"],
            "X-FL-Site-Token": second_site["site_token"],
        }
        second_update = encrypt_local_parameters(
            config["public_key_n"],
            [0.75, 0.25],
            20,
            config["minimum_local_examples"],
        )
        completed = self.client.post(
            f"/api/v1/federated-learning/rounds/{round_info['round_id']}/updates",
            headers=second_headers,
            json=second_update,
        )
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(completed.json()["status"], "completed")
        self.assertEqual(
            self.client.get("/api/v1/federated-learning/models").json()[0]["task_id"],
            "brain_mri_classification",
        )

    def test_synthetic_demo_endpoint_returns_trained_evaluation_summary(self):
        response = self.client.post(
            "/api/v1/federated-learning/demo-round",
            json={"task_id": "brain_mri_classification", "parameter_count": 52},
        )
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertEqual(result["status"], "completed")
        self.assertTrue(result["synthetic_only"])
        self.assertEqual(result["mode"], "synthetic_demo")
        self.assertIn("model_version_id", result)
        self.assertEqual(result["round_count"], 3)
        self.assertIn("held_out_metrics", result)
        self.assertEqual(len(result["round_metrics"]), 3)

    def test_benchmark_has_grouped_site_holdout_metrics_and_reproducible_hashes(self):
        first = run_brain_mri_benchmark(repeats=3, rounds=2, local_epochs=1)
        second = run_brain_mri_benchmark(repeats=3, rounds=2, local_epochs=1)

        self.assertTrue(first["synthetic_only"])
        self.assertTrue(first["dataset"]["patient_group_split_verified"])
        self.assertEqual(first["dataset"]["dataset_sha256"], second["dataset"]["dataset_sha256"])
        cohort_hashes = first["dataset"]["dataset_sha256_by_repeat"]
        self.assertEqual(len(cohort_hashes), 3)
        self.assertEqual(len(set(cohort_hashes)), 3)
        self.assertEqual(cohort_hashes, second["dataset"]["dataset_sha256_by_repeat"])
        self.assertEqual(
            first["configuration"]["dataset_seeds"],
            [run["dataset_seed"] for run in first["dataset"]["cohorts_by_repeat"]],
        )
        self.assertTrue(all(run["patient_group_split_verified"] for run in first["dataset"]["cohorts_by_repeat"]))
        self.assertTrue(
            all(
                len(run["training_sites"]) == 3
                and len(run["held_out_site"]["site_name"]) > 0
                for run in first["dataset"]["cohorts_by_repeat"]
            )
        )
        self.assertEqual(first["configuration_sha256"], second["configuration_sha256"])
        self.assertEqual(
            first["metrics"]["fedavg"]["model_sha256_by_repeat"],
            second["metrics"]["fedavg"]["model_sha256_by_repeat"],
        )
        self.assertEqual(
            set(first["metrics"]),
            {"local_only", "fedavg", "fedprox", "centralized_reference"},
        )
        for metrics in first["metrics"].values():
            self.assertGreaterEqual(metrics["macro_f1"]["mean"], 0.0)
            self.assertLessEqual(metrics["macro_f1"]["mean"], 1.0)
            self.assertEqual(set(metrics["per_class_recall"]), {"No Tumor", "Glioma", "Meningioma", "Pituitary"})
        with self.assertRaisesRegex(ValueError, "training budget is too large"):
            run_brain_mri_benchmark(repeats=10, rounds=30, local_epochs=10)

    def test_benchmark_endpoint_persists_result_and_requires_doctor(self):
        anonymous_app = FastAPI()
        anonymous_app.include_router(federated_benchmark_api.router, prefix="/api/v1")
        anonymous_client = TestClient(anonymous_app)
        unauthorized = anonymous_client.post(
            "/api/v1/federated-learning/benchmark",
            json={"repeats": 1, "rounds": 2, "local_epochs": 1},
        )
        self.assertEqual(unauthorized.status_code, 401)

        response = self.client.post(
            "/api/v1/federated-learning/benchmark",
            json={"repeats": 1, "rounds": 2, "local_epochs": 1},
        )
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        self.assertTrue(result["synthetic_only"])
        saved = self.client.get("/api/v1/federated-learning/benchmark")
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertEqual(saved.json()[0]["experiment_id"], result["experiment_id"])


if __name__ == "__main__":
    unittest.main()
