import base64
import io
import uuid
from typing import Any, Dict

import numpy as np
from PIL import Image

from backend.app.db.database import get_connection
from backend.app.services.prediction_service import prediction_service


class DetectionAgent:
    def __init__(self):
        self.name = "Pretrained Brain MRI Research Classifier"

    def _create_preview(self, scan_bytes: bytes, pixel_array: np.ndarray) -> str:
        try:
            image = Image.open(io.BytesIO(scan_bytes))
            image.load()
            image = image.convert("RGB")
        except (OSError, ValueError):
            pixels = np.asarray(pixel_array, dtype=np.float32)
            pixels = np.nan_to_num(pixels, nan=0.0, posinf=0.0, neginf=0.0)
            low, high = np.percentile(pixels, (1, 99))
            if high <= low:
                pixels = np.zeros(pixels.shape, dtype=np.uint8)
            else:
                pixels = np.clip((pixels - low) * (255.0 / (high - low)), 0, 255).astype(np.uint8)
            image = Image.fromarray(pixels, mode="L").convert("RGB")

        image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("ascii")

    def analyze_scan(
        self,
        scan_bytes: bytes,
        patient_id: str,
        target_protocol: str = "Brain Tumor",
        file_name: str = "scan_image.png"
    ) -> Dict[str, Any]:
        result = prediction_service.run_pipeline(
            scan_bytes,
            target_disease=target_protocol,
            user_patient_id=patient_id
        )
        metadata, pixel_array = prediction_service.parse_any_image_or_dicom(
            scan_bytes,
            target_disease=target_protocol,
            user_patient_id=patient_id
        )
        raw_scan_b64 = self._create_preview(scan_bytes, pixel_array)
        scan_id = f"SCN-{uuid.uuid4().hex[:10].upper()}"
        conn = get_connection()
        try:
            conn.execute(
                """
                INSERT INTO scans (
                    scan_id, patient_id, scan_type, file_name, file_format, diagnosis,
                    stage, confidence, risk_level, segmentation_mask_b64, highlight_b64,
                    raw_scan_b64, lesion_cx, lesion_cy
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, NULL, NULL, NULL, ?, NULL, NULL)
                """,
                (
                    scan_id,
                    patient_id,
                    target_protocol,
                    file_name,
                    metadata.image_format,
                    result.primary_diagnosis,
                    result.confidence_score,
                    raw_scan_b64
                )
            )
            conn.commit()
        finally:
            conn.close()

        return {
            "scan_id": scan_id,
            "patient_id": patient_id,
            "diagnosis": result.primary_diagnosis,
            "confidence": result.confidence_score,
            "federated_label": None,
            "federated_label_confirmed_at": None,
            "eligible_for_federated_training": False,
            "class_probabilities": result.class_probabilities,
            "model_name": result.model_name,
            "model_source_url": result.model_source_url,
            "format": metadata.image_format,
            "raw_scan_b64": raw_scan_b64,
            "prediction_schema": result.model_dump()
        }


detection_agent = DetectionAgent()
