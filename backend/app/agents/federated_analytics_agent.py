import secrets
from typing import Any

from phe import paillier

from backend.app.core.config import settings
from federated.client import ANALYTICS_METRICS, MAX_METRIC_COUNT, SyntheticAnalyticsClient


class FederatedAnalyticsAgent:
    """Demonstrate encrypted aggregation using synthetic, site-local metrics only."""

    def run_synthetic_aggregation(self) -> dict[str, Any]:
        site_ids = tuple(settings.FL_TENANTS)
        if len(site_ids) < 2 or len(set(site_ids)) != len(site_ids):
            raise ValueError("Federated analytics requires at least two unique configured sites.")

        public_key, private_key = paillier.generate_paillier_keypair(n_length=2048)

        clients = [SyntheticAnalyticsClient(site_id) for site_id in site_ids]
        encrypted_updates = [
            client.encrypt_local_summary(public_key)
            for client in clients
        ]

        encrypted_totals = {
            metric: sum(update["metrics"][metric] for update in encrypted_updates)
            for metric in ANALYTICS_METRICS
        }

        aggregate_only = {
            metric: private_key.decrypt(ciphertext)
            for metric, ciphertext in encrypted_totals.items()
        }
        if any(value > MAX_METRIC_COUNT * len(site_ids) for value in aggregate_only.values()):
            raise ValueError("Decrypted aggregate exceeded the configured metric bounds.")

        encrypted_updates.clear()
        encrypted_totals.clear()
        return {
            "round_id": secrets.token_hex(8),
            "status": "completed",
            "mode": "synthetic_demonstration",
            "algorithm": "Paillier additive homomorphic encryption",
            "key_size_bits": public_key.n.bit_length(),
            "participating_sites": list(site_ids),
            "site_metrics_returned": False,
            "patient_data_used": False,
            "differential_privacy_applied": False,
            "aggregate_metrics": aggregate_only,
            "notice": (
                "Synthetic demonstration only. The current app does not connect hospital clients "
                "or read patient records. This prototype does not provide differential privacy, "
                "production key custody, or a production secure multi-party protocol."
            ),
        }


federated_analytics_agent = FederatedAnalyticsAgent()
