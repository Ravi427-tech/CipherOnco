import hashlib
import hmac
import json
import math
import secrets
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

import numpy as np
from phe import paillier
from phe.paillier import EncryptedNumber

from backend.app.core.config import settings
from backend.app.db.database import get_connection, is_postgres
from federated.benchmark import (
    CLASS_NAMES,
    FEATURE_COUNT,
    _evaluate,
    _make_synthetic_data,
    _train,
)
from federated.training_client import MODEL_PARAMETER_COUNT, encrypt_local_parameters


FEDERATED_TASKS = {
    "brain_mri_classification": {
        "name": "Brain MRI four-class classification",
        "description": "No Tumor, Glioma, Meningioma, and Pituitary research labels.",
    },
    "brain_tumor_segmentation": {
        "name": "Brain tumor segmentation",
        "description": "Requires site-local MRI images and expert segmentation masks.",
    },
    "treatment_response_prediction": {
        "name": "Treatment response prediction",
        "description": "Requires separately governed local outcome and treatment data.",
    },
}
SYNTHETIC_MRI_ROUNDS = 3
SYNTHETIC_MRI_LOCAL_EPOCHS = 3


def _token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class FederatedLearningAgent:
    """Coordinates bounded Paillier-encrypted FedAvg proof-of-concept rounds."""

    def __init__(self):
        self._round_keys: dict[str, tuple[paillier.PaillierPublicKey, paillier.PaillierPrivateKey]] = {}
        self._lock = threading.RLock()

    def authenticate_site(self, site_id: str, token: str) -> bool:
        if not site_id or not token:
            return False
        connection = get_connection()
        try:
            row = connection.execute(
                "SELECT token_hash, status FROM federated_sites WHERE site_id = ?",
                (site_id,),
            ).fetchone()
            if row is None or row["status"] != "active":
                return False
            return hmac.compare_digest(row["token_hash"], _token_digest(token))
        finally:
            connection.close()

    def list_sites(self) -> list[dict[str, Any]]:
        connection = get_connection()
        try:
            rows = connection.execute(
                """
                SELECT site_id, site_name, status, created_at, last_seen_at
                FROM federated_sites WHERE is_demo = 0 ORDER BY created_at DESC
                """
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def create_site(self, site_name: str, *, is_demo: bool = False) -> dict[str, str]:
        cleaned_name = " ".join(site_name.split())
        if not cleaned_name or len(cleaned_name) > 120 or any(ord(char) < 32 for char in cleaned_name):
            raise ValueError("Site name must contain 1 to 120 printable characters.")
        site_id = f"SITE-{uuid.uuid4().hex[:12].upper()}"
        token = secrets.token_urlsafe(32)
        connection = get_connection()
        try:
            connection.execute(
                """
                INSERT INTO federated_sites (site_id, site_name, token_hash, is_demo)
                VALUES (?, ?, ?, ?)
                """,
                (site_id, cleaned_name, _token_digest(token), int(is_demo)),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return {"site_id": site_id, "site_name": cleaned_name, "site_token": token}

    def set_site_status(self, site_id: str, status: str) -> dict[str, Any]:
        if status not in {"active", "revoked"}:
            raise ValueError("Site status must be active or revoked.")
        connection = get_connection()
        try:
            result = connection.execute(
                "UPDATE federated_sites SET status = ? WHERE site_id = ?",
                (status, site_id),
            )
            if result.rowcount == 0:
                raise LookupError("Federated site was not found.")
            connection.commit()
            row = connection.execute(
                "SELECT site_id, site_name, status FROM federated_sites WHERE site_id = ?",
                (site_id,),
            ).fetchone()
            return dict(row)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def rotate_site_token(self, site_id: str) -> dict[str, str]:
        token = secrets.token_urlsafe(32)
        connection = get_connection()
        try:
            result = connection.execute(
                """
                UPDATE federated_sites
                SET token_hash = ?, status = 'active'
                WHERE site_id = ?
                """,
                (_token_digest(token), site_id),
            )
            if result.rowcount == 0:
                raise LookupError("Federated site was not found.")
            connection.commit()
            row = connection.execute(
                "SELECT site_name FROM federated_sites WHERE site_id = ?",
                (site_id,),
            ).fetchone()
            return {"site_id": site_id, "site_name": row["site_name"], "site_token": token}
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def create_round(
        self,
        task_id: str,
        parameter_count: int,
        minimum_sites: int,
        *,
        synthetic_demo: bool = False,
        initial_parameters_override: list[float] | None = None,
    ) -> dict[str, Any]:
        if task_id not in FEDERATED_TASKS:
            raise ValueError("Select one of the configured federated research tasks.")
        if not 1 <= settings.FL_MAX_PARAMETERS <= 256:
            raise RuntimeError("FL_MAX_PARAMETERS must be between 1 and 256 for this prototype.")
        if not 1 <= settings.FL_MIN_LOCAL_EXAMPLES <= 100000:
            raise RuntimeError("FL_MIN_LOCAL_EXAMPLES must be between 1 and 100000.")
        if type(parameter_count) is not int or not 1 <= parameter_count <= settings.FL_MAX_PARAMETERS:
            raise ValueError(f"Parameter count must be between 1 and {settings.FL_MAX_PARAMETERS}.")
        if type(minimum_sites) is not int or minimum_sites < 2:
            raise ValueError("A federated round requires at least two sites.")

        connection = get_connection()
        try:
            active_sites = connection.execute(
                """
                SELECT COUNT(*) FROM federated_sites
                WHERE status = 'active' AND is_demo = ?
                """,
                (int(synthetic_demo),),
            ).fetchone()[0]
            if not synthetic_demo and active_sites < minimum_sites:
                raise ValueError("Enroll enough active sites before starting this round.")
            if synthetic_demo and minimum_sites != 2:
                raise ValueError("Synthetic example rounds use exactly two simulated sites.")

            latest_model = connection.execute(
                """
                SELECT parameters_json FROM federated_models
                WHERE task_id = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (task_id,),
            ).fetchone()
            initial_parameters = (
                initial_parameters_override
                if initial_parameters_override is not None
                else (
                    json.loads(latest_model["parameters_json"])
                    if latest_model is not None
                    else [0.0] * parameter_count
                )
            )
            if initial_parameters_override is not None and not synthetic_demo:
                raise ValueError("Initial parameter overrides are reserved for the synthetic training demo.")
            if len(initial_parameters) != parameter_count:
                raise ValueError("Parameter count must match the latest model version for this task.")
            if any(
                isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
                for value in initial_parameters
            ):
                raise ValueError("Initial model parameters must be finite numeric values.")

            public_key, private_key = paillier.generate_paillier_keypair(n_length=2048)
            round_id = f"FLR-{uuid.uuid4().hex[:12].upper()}"
            connection.execute(
                """
                INSERT INTO federated_rounds (
                    round_id, task_id, mode, status, minimum_sites, parameter_count,
                    initial_parameters_json, public_key_n
                ) VALUES (?, ?, ?, 'collecting', ?, ?, ?, ?)
                """,
                (
                    round_id,
                    task_id,
                    "synthetic_demo" if synthetic_demo else "site_clients",
                    minimum_sites,
                    parameter_count,
                    json.dumps(initial_parameters, separators=(",", ":")),
                    str(public_key.n),
                ),
            )
            connection.commit()
            self._round_keys[round_id] = (public_key, private_key)
            return {
                "round_id": round_id,
                "task_id": task_id,
                "mode": "synthetic_demo" if synthetic_demo else "site_clients",
                "status": "collecting",
                "minimum_sites": minimum_sites,
                "parameter_count": parameter_count,
                "initial_parameters": initial_parameters,
                "public_key_n": str(public_key.n),
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def run_synthetic_example(self, task_id: str, parameter_count: int) -> dict[str, Any]:
        """Run synthetic, site-local classifier training through encrypted FedAvg rounds."""
        if task_id != "brain_mri_classification":
            raise ValueError(
                "The working synthetic training demo currently supports brain MRI classification only."
            )
        if parameter_count != MODEL_PARAMETER_COUNT:
            raise ValueError(
                f"The four-class, 12-feature research classifier requires exactly {MODEL_PARAMETER_COUNT} parameters."
            )

        with self._lock:
            demo_sites: list[dict[str, str]] = []
            round_ids: list[str] = []
            result: dict[str, Any] | None = None
            try:
                for index in (1, 2):
                    demo_sites.append(
                        self.create_site(f"Synthetic demonstration site {index}", is_demo=True)
                    )
                synthetic_data = _make_synthetic_data(20261009)
                training_sites = synthetic_data["clients"][:2]
                held_out_site = synthetic_data["holdout"]
                global_parameters = [0.0] * MODEL_PARAMETER_COUNT
                round_metrics: list[dict[str, Any]] = []

                for round_number in range(1, SYNTHETIC_MRI_ROUNDS + 1):
                    round_info = self.create_round(
                        task_id,
                        parameter_count,
                        minimum_sites=2,
                        synthetic_demo=True,
                        initial_parameters_override=global_parameters,
                    )
                    round_id = round_info["round_id"]
                    round_ids.append(round_id)
                    global_matrix = np.asarray(
                        global_parameters,
                        dtype=np.float64,
                    ).reshape(FEATURE_COUNT + 1, len(CLASS_NAMES))
                    local_updates = [
                        _train(
                            site["features"],
                            site["labels"],
                            global_matrix,
                            SYNTHETIC_MRI_LOCAL_EPOCHS,
                        )
                        for site in training_sites
                    ]
                    public_key, _ = self._round_keys[round_id]
                    for demo_site, site_data, local_parameters in zip(
                        demo_sites,
                        training_sites,
                        local_updates,
                    ):
                        update = encrypt_local_parameters(
                            str(public_key.n),
                            local_parameters.reshape(-1).tolist(),
                            len(site_data["labels"]),
                            settings.FL_MIN_LOCAL_EXAMPLES,
                        )
                        result = self.submit_encrypted_update(
                            round_id,
                            demo_site["site_id"],
                            update["encrypted_parameters"],
                            update["encrypted_example_count"],
                        )
                    if result is None or result["status"] != "completed":
                        raise RuntimeError("Synthetic encrypted FedAvg round did not complete.")

                    connection = get_connection()
                    try:
                        model_row = connection.execute(
                            "SELECT parameters_json FROM federated_models WHERE model_version_id = ?",
                            (result["model_version_id"],),
                        ).fetchone()
                    finally:
                        connection.close()
                    if model_row is None:
                        raise RuntimeError("The completed synthetic round has no persisted global model.")
                    global_parameters = json.loads(model_row["parameters_json"])
                    evaluation = _evaluate(
                        held_out_site["features"],
                        held_out_site["labels"],
                        np.asarray(global_parameters, dtype=np.float64).reshape(
                            FEATURE_COUNT + 1,
                            len(CLASS_NAMES),
                        ),
                    )
                    round_metrics.append(
                        {
                            "round": round_number,
                            "model_version_id": result["model_version_id"],
                            "held_out_accuracy": evaluation["accuracy"],
                            "held_out_macro_f1": evaluation["macro_f1"],
                        }
                    )

                final_evaluation = _evaluate(
                    held_out_site["features"],
                    held_out_site["labels"],
                    np.asarray(global_parameters, dtype=np.float64).reshape(
                        FEATURE_COUNT + 1,
                        len(CLASS_NAMES),
                    ),
                )
                return {
                    **result,
                    "task_id": task_id,
                    "mode": "synthetic_demo",
                    "synthetic_only": True,
                    "model_parameters_returned": False,
                    "round_count": len(round_metrics),
                    "local_epochs_per_round": SYNTHETIC_MRI_LOCAL_EPOCHS,
                    "parameter_count": MODEL_PARAMETER_COUNT,
                    "class_names": list(CLASS_NAMES),
                    "feature_count": FEATURE_COUNT,
                    "synthetic_training_sites": [
                        {
                            "site_name": site["site_name"],
                            "synthetic_examples": len(site["labels"]),
                        }
                        for site in training_sites
                    ],
                    "held_out_site": {
                        "site_name": held_out_site["site_name"],
                        "synthetic_examples": len(held_out_site["labels"]),
                    },
                    "held_out_metrics": {
                        "accuracy": final_evaluation["accuracy"],
                        "macro_f1": final_evaluation["macro_f1"],
                        "per_class_recall": {
                            name: recall
                            for name, recall in zip(
                                CLASS_NAMES,
                                final_evaluation["per_class_recall"],
                            )
                        },
                    },
                    "round_metrics": round_metrics,
                    "synthetic_dataset_sha256": synthetic_data["dataset_sha256"],
                    "notice": (
                        "This completed multi-round training run used generated 12-feature data and two "
                        "simulated local clients. Updates were Paillier-encrypted for aggregation, but the "
                        "clients ran in this same application process. No MRI images, patient records, or "
                        "real hospital data were accessed. Metrics are teaching-demo results, not clinical evidence."
                    ),
                }
            finally:
                for round_id in round_ids:
                    self._round_keys.pop(round_id, None)
                connection = get_connection()
                try:
                    for round_id in round_ids:
                        connection.execute(
                            "DELETE FROM federated_updates WHERE round_id = ?",
                            (round_id,),
                        )
                        current_round = connection.execute(
                            "SELECT status FROM federated_rounds WHERE round_id = ?",
                            (round_id,),
                        ).fetchone()
                        if current_round and current_round["status"] == "collecting":
                            connection.execute(
                                "UPDATE federated_rounds SET status = 'failed' WHERE round_id = ?",
                                (round_id,),
                            )
                    for site in demo_sites:
                        connection.execute(
                            "DELETE FROM federated_sites WHERE site_id = ? AND is_demo = 1",
                            (site["site_id"],),
                        )
                    connection.commit()
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    connection.close()

    def get_round_config(self, round_id: str, site_id: str) -> dict[str, Any]:
        with self._lock:
            connection = get_connection()
            try:
                row = connection.execute(
                    "SELECT * FROM federated_rounds WHERE round_id = ?",
                    (round_id,),
                ).fetchone()
                if row is None:
                    raise LookupError("Federated round was not found.")
                if row["status"] != "collecting":
                    raise ValueError("This federated round is no longer accepting site updates.")
                if round_id not in self._round_keys:
                    self._fail_interrupted_round(connection, round_id)
                    raise ValueError("This round cannot resume after a coordinator restart; create a new round.")
                connection.execute(
                    "UPDATE federated_sites SET last_seen_at = CURRENT_TIMESTAMP WHERE site_id = ?",
                    (site_id,),
                )
                connection.commit()
                return {
                    "round_id": round_id,
                    "task_id": row["task_id"],
                    "initial_parameters": json.loads(row["initial_parameters_json"]),
                    "public_key_n": row["public_key_n"],
                    "minimum_local_examples": settings.FL_MIN_LOCAL_EXAMPLES,
                    "notice": "Train locally at the site. Never send patient records or local examples.",
                }
            finally:
                connection.close()

    def submit_encrypted_update(
        self,
        round_id: str,
        site_id: str,
        encrypted_parameters: list[dict[str, Any]],
        encrypted_example_count: dict[str, Any],
    ) -> dict[str, Any]:
        with self._lock:
            connection = get_connection()
            try:
                round_row = connection.execute(
                    "SELECT * FROM federated_rounds WHERE round_id = ?",
                    (round_id,),
                ).fetchone()
                if round_row is None:
                    raise LookupError("Federated round was not found.")
                if round_row["status"] != "collecting":
                    raise ValueError("This federated round is no longer accepting updates.")
                if round_id not in self._round_keys:
                    self._fail_interrupted_round(connection, round_id)
                    raise ValueError("This round cannot resume after a coordinator restart; create a new round.")
                if len(encrypted_parameters) != round_row["parameter_count"]:
                    raise ValueError("Encrypted update does not match this round's model size.")
                if connection.execute(
                    "SELECT 1 FROM federated_updates WHERE round_id = ? AND site_id = ?",
                    (round_id, site_id),
                ).fetchone():
                    raise ValueError("This site has already submitted an update to the round.")

                public_key, private_key = self._round_keys[round_id]
                for value in encrypted_parameters:
                    self._parse_encrypted_number(public_key, value)
                self._parse_encrypted_number(public_key, encrypted_example_count)
                connection.execute(
                    """
                    INSERT INTO federated_updates (
                        round_id, site_id, encrypted_parameters, encrypted_example_count
                    ) VALUES (?, ?, ?, ?)
                    """,
                    (
                        round_id,
                        site_id,
                        json.dumps(encrypted_parameters, separators=(",", ":")),
                        json.dumps(encrypted_example_count, separators=(",", ":")),
                    ),
                )
                connection.execute(
                    "UPDATE federated_sites SET last_seen_at = CURRENT_TIMESTAMP WHERE site_id = ?",
                    (site_id,),
                )
                received = connection.execute(
                    "SELECT COUNT(*) FROM federated_updates WHERE round_id = ?",
                    (round_id,),
                ).fetchone()[0]
                connection.execute(
                    "UPDATE federated_rounds SET participating_sites = ? WHERE round_id = ?",
                    (received, round_id),
                )

                if received < round_row["minimum_sites"]:
                    connection.commit()
                    return {"round_id": round_id, "status": "collecting", "participating_sites": received}

                update_rows = connection.execute(
                    "SELECT encrypted_parameters, encrypted_example_count FROM federated_updates WHERE round_id = ?",
                    (round_id,),
                ).fetchall()
                encrypted_parameter_totals = [
                    sum(
                        self._parse_encrypted_number(public_key, item)
                        for update_row in update_rows
                        for item in [json.loads(update_row["encrypted_parameters"])[index]]
                    )
                    for index in range(round_row["parameter_count"])
                ]
                encrypted_example_total = sum(
                    self._parse_encrypted_number(public_key, json.loads(update_row["encrypted_example_count"]))
                    for update_row in update_rows
                )
                total_examples = private_key.decrypt(encrypted_example_total)
                if total_examples < round_row["minimum_sites"] * settings.FL_MIN_LOCAL_EXAMPLES:
                    raise ValueError("The combined local cohort is below the configured minimum.")
                if total_examples > received * 100000:
                    raise ValueError("The combined local cohort exceeds the allowed bound.")

                global_parameters = [
                    private_key.decrypt(encrypted_total) / total_examples
                    for encrypted_total in encrypted_parameter_totals
                ]
                if any(not math.isfinite(value) or abs(value) > 1_000_000 for value in global_parameters):
                    raise ValueError("Aggregated model parameters are outside the allowed numeric bounds.")

                model_version_id = f"FLM-{uuid.uuid4().hex[:12].upper()}"
                created_at = datetime.now(timezone.utc).replace(tzinfo=None)
                if not is_postgres():
                    created_at = created_at.isoformat(sep=" ")
                connection.execute(
                    """
                    INSERT INTO federated_models (
                        model_version_id, task_id, round_id, parameters_json, created_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        model_version_id,
                        round_row["task_id"],
                        round_id,
                        json.dumps(global_parameters, separators=(",", ":")),
                        created_at,
                    ),
                )
                connection.execute(
                    """
                    UPDATE federated_rounds
                    SET status = 'completed', completed_at = CURRENT_TIMESTAMP, model_version_id = ?
                    WHERE round_id = ?
                    """,
                    (model_version_id, round_id),
                )
                connection.commit()
                del self._round_keys[round_id]
                return {
                    "round_id": round_id,
                    "status": "completed",
                    "participating_sites": received,
                    "model_version_id": model_version_id,
                }
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()

    @staticmethod
    def _parse_encrypted_number(
        public_key: paillier.PaillierPublicKey,
        value: dict[str, Any],
    ) -> EncryptedNumber:
        if not isinstance(value, dict) or set(value) != {"ciphertext", "exponent"}:
            raise ValueError("Malformed encrypted update value.")
        ciphertext = value["ciphertext"]
        exponent = value["exponent"]
        if (
            not isinstance(ciphertext, str)
            or not ciphertext.isdecimal()
            or type(exponent) is not int
            or not -100 <= exponent <= 0
        ):
            raise ValueError("Encrypted update contains an invalid number representation.")
        ciphertext_int = int(ciphertext)
        if (
            not 1 < ciphertext_int < public_key.nsquare
            or math.gcd(ciphertext_int, public_key.n) != 1
        ):
            raise ValueError("Encrypted update ciphertext is outside the allowed key range.")
        return EncryptedNumber(public_key, ciphertext_int, exponent)

    @staticmethod
    def _fail_interrupted_round(connection, round_id: str) -> None:
        connection.execute(
            "DELETE FROM federated_updates WHERE round_id = ?",
            (round_id,),
        )
        connection.execute(
            "UPDATE federated_rounds SET status = 'failed' WHERE round_id = ? AND status = 'collecting'",
            (round_id,),
        )
        connection.commit()

    def fail_interrupted_rounds(self) -> None:
        with self._lock:
            connection = get_connection()
            try:
                connection.execute(
                    """
                    DELETE FROM federated_updates
                    WHERE round_id IN (
                        SELECT round_id FROM federated_rounds WHERE status = 'collecting'
                    )
                    """
                )
                connection.execute(
                    "UPDATE federated_rounds SET status = 'failed' WHERE status = 'collecting'"
                )
                connection.commit()
                self._round_keys.clear()
            finally:
                connection.close()

    def list_rounds(self) -> list[dict[str, Any]]:
        connection = get_connection()
        try:
            rows = connection.execute(
                """
                SELECT round_id, task_id, mode, status, minimum_sites, parameter_count,
                       participating_sites, created_at, completed_at, model_version_id
                FROM federated_rounds ORDER BY created_at DESC LIMIT 100
                """
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def list_models(self) -> list[dict[str, Any]]:
        connection = get_connection()
        try:
            rows = connection.execute(
                """
                SELECT model_version_id, task_id, round_id, created_at
                FROM federated_models ORDER BY created_at DESC LIMIT 100
                """
            ).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()


federated_learning_agent = FederatedLearningAgent()
