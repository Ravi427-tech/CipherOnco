import secrets
from typing import Any

from phe import paillier

ANALYTICS_METRICS = (
    "scans_received",
    "scans_reviewed",
    "symptom_reports",
    "patient_followups",
)
MIN_SITE_COHORT_SIZE = 20
MAX_METRIC_COUNT = 10000


class SyntheticAnalyticsClient:
    """Synthetic site simulator that emits encrypted aggregate counts only."""

    def __init__(self, site_id: str):
        if not site_id.strip():
            raise ValueError("Site ID is required.")
        self.site_id = site_id

    def _make_local_summary(self) -> dict[str, int]:
        cohort_size = secrets.randbelow(181) + MIN_SITE_COHORT_SIZE
        scans_received = secrets.randbelow(cohort_size + 1)
        return {
            "scans_received": scans_received,
            "scans_reviewed": secrets.randbelow(scans_received + 1),
            "symptom_reports": secrets.randbelow(cohort_size * 2 + 1),
            "patient_followups": secrets.randbelow(cohort_size + 1),
        }

    def encrypt_local_summary(self, public_key: paillier.PaillierPublicKey) -> dict[str, Any]:
        local_summary = self._make_local_summary()
        if set(local_summary) != set(ANALYTICS_METRICS):
            raise ValueError("A site generated an unexpected analytics metric set.")
        if any(
            type(value) is not int or value < 0 or value > MAX_METRIC_COUNT
            for value in local_summary.values()
        ):
            raise ValueError("Site analytics must be bounded non-negative integer counts.")
        encrypted_summary = {
            name: public_key.encrypt(local_summary[name])
            for name in ANALYTICS_METRICS
        }
        del local_summary
        return {"site_id": self.site_id, "metrics": encrypted_summary}
