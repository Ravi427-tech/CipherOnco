import json

from backend.app.agents.federated_analytics_agent import federated_analytics_agent


def run_federated_analytics_simulation() -> dict:
    """Run the synthetic-only Paillier encrypted aggregate demo."""
    return federated_analytics_agent.run_synthetic_aggregation()


if __name__ == "__main__":
    print(json.dumps(run_federated_analytics_simulation(), indent=2))
