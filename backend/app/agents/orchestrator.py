from typing import Any, Dict

from backend.app.agents.detection_agent import detection_agent
from backend.app.agents.knowledge_agent import knowledge_agent


class AgenticWorkflowOrchestrator:
    """Coordinates bounded research-scan steps without generating clinical decisions."""

    def run_scan_review(
        self,
        scan_bytes: bytes,
        patient_id: str,
        file_name: str,
        target_protocol: str = "Brain Tumor",
    ) -> Dict[str, Any]:
        classification = detection_agent.analyze_scan(
            scan_bytes=scan_bytes,
            patient_id=patient_id,
            target_protocol=target_protocol,
            file_name=file_name,
        )
        evidence = knowledge_agent.query_guidelines(
            f"{classification['diagnosis']} {target_protocol} image classification"
        )
        return {
            **classification,
            "workflow": {
                "status": "completed",
                "steps": [
                    {"agent": "Detection", "status": "completed", "output": "Single-slice research classification"},
                    {
                        "agent": "Knowledge",
                        "status": "completed" if evidence else "no_verified_sources",
                        "output": "Retrieved operator-verified local references" if evidence else "No verified reference library configured",
                    },
                    {"agent": "Treatment", "status": "not_run", "output": "Requires independent clinician-authored plan"},
                ],
                "evidence": evidence,
                "clinical_decisions_generated": False,
            },
        }


careai_orchestrator = AgenticWorkflowOrchestrator()
