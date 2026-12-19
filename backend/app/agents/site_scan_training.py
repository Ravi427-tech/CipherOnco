import base64
import binascii
from typing import Any

from backend.app.db.database import get_connection
from backend.app.core.config import settings
from federated.training_client import create_confirmed_scan_training_adapter


def load_confirmed_brain_mri_scans() -> list[dict[str, Any]]:
    """Read doctor-confirmed scan previews from this site's local database only."""
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT raw_scan_b64, federated_label
            FROM scans
            WHERE scan_type = 'Brain Tumor'
              AND raw_scan_b64 IS NOT NULL
              AND federated_label IS NOT NULL
            ORDER BY federated_label_confirmed_at, scan_id
            """
        ).fetchall()
    finally:
        connection.close()

    records = []
    for row in rows:
        try:
            image_bytes = base64.b64decode(row["raw_scan_b64"], validate=True)
        except (binascii.Error, ValueError) as error:
            raise RuntimeError("A locally stored confirmed scan preview is invalid; no update was sent.") from error
        records.append({"image_bytes": image_bytes, "label": row["federated_label"]})
    return records


def create_local_brain_mri_training_adapter(*, local_epochs: int = 3):
    """Create the site adapter used with run_site_round; images and labels remain local."""
    return create_confirmed_scan_training_adapter(
        load_confirmed_brain_mri_scans,
        local_epochs=local_epochs,
        minimum_local_examples=settings.FL_MIN_LOCAL_EXAMPLES,
    )
