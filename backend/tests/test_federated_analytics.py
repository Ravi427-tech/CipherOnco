import unittest
from unittest.mock import patch

from phe import paillier

from backend.app.agents.federated_analytics_agent import FederatedAnalyticsAgent
from backend.app.core.config import settings
from federated.client import SyntheticAnalyticsClient


class FederatedAnalyticsTests(unittest.TestCase):
    def test_site_client_returns_encrypted_bounded_metrics(self):
        public_key, private_key = paillier.generate_paillier_keypair(n_length=512)
        client = SyntheticAnalyticsClient("Test_Site")

        with patch.object(
            client,
            "_make_local_summary",
            return_value={
                "scans_received": 3,
                "scans_reviewed": 2,
                "symptom_reports": 4,
                "patient_followups": 1,
            },
        ):
            update = client.encrypt_local_summary(public_key)

        self.assertEqual(update["site_id"], "Test_Site")
        self.assertEqual(
            {name: private_key.decrypt(value) for name, value in update["metrics"].items()},
            {
                "scans_received": 3,
                "scans_reviewed": 2,
                "symptom_reports": 4,
                "patient_followups": 1,
            },
        )
        self.assertNotIn("private_key", update)

    def test_aggregation_returns_only_homomorphically_combined_totals(self):
        class DeterministicClient:
            def __init__(self, site_id):
                self.site_id = site_id

            def encrypt_local_summary(self, public_key):
                values = {
                    "Site_A": (1, 2, 3, 4),
                    "Site_B": (5, 6, 7, 8),
                    "Site_C": (9, 10, 11, 12),
                }[self.site_id]
                metric_names = (
                    "scans_received",
                    "scans_reviewed",
                    "symptom_reports",
                    "patient_followups",
                )
                return {
                    "site_id": self.site_id,
                    "metrics": {
                        name: public_key.encrypt(value)
                        for name, value in zip(metric_names, values)
                    },
                }

        with (
            patch.object(settings, "FL_TENANTS", ["Site_A", "Site_B", "Site_C"]),
            patch("backend.app.agents.federated_analytics_agent.SyntheticAnalyticsClient", DeterministicClient),
        ):
            result = FederatedAnalyticsAgent().run_synthetic_aggregation()

        self.assertEqual(
            result["aggregate_metrics"],
            {
                "scans_received": 15,
                "scans_reviewed": 18,
                "symptom_reports": 21,
                "patient_followups": 24,
            },
        )
        self.assertEqual(result["algorithm"], "Paillier additive homomorphic encryption")
        self.assertFalse(result["site_metrics_returned"])
        self.assertFalse(result["patient_data_used"])
        self.assertNotIn("site_metrics", result)

    def test_requires_multiple_unique_sites(self):
        with patch.object(settings, "FL_TENANTS", ["Only_Site"]):
            with self.assertRaisesRegex(ValueError, "at least two unique"):
                FederatedAnalyticsAgent().run_synthetic_aggregation()


if __name__ == "__main__":
    unittest.main()
