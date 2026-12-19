from typing import Any, Dict

from backend.app.services.clinical_trials_service import clinical_trials_service


class ClinicalTrialsAgent:
    """Retrieves public trial registry records without assessing eligibility."""

    def search_by_condition(self, condition: str, page_size: int = 10) -> Dict[str, Any]:
        return clinical_trials_service.search(condition, page_size)

    def get_cancer_trends(self) -> Dict[str, Any]:
        return clinical_trials_service.get_cancer_trends()


clinical_trials_agent = ClinicalTrialsAgent()
