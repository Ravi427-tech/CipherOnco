import unittest
from unittest.mock import Mock, patch

import requests

from backend.app.services.clinical_trials_service import ClinicalTrialsService


def study(nct_id, updated, status, phase, conditions):
    return {
        "protocolSection": {
            "identificationModule": {
                "nctId": nct_id,
                "briefTitle": f"Study {nct_id}",
            },
            "statusModule": {
                "overallStatus": status,
                "lastUpdatePostDateStruct": {"date": updated},
            },
            "designModule": {
                "studyType": "INTERVENTIONAL",
                "phases": [phase] if phase else [],
            },
            "conditionsModule": {"conditions": conditions},
            "descriptionModule": {"briefSummary": "Public registry description."},
        }
    }


class ClinicalTrialTrendTests(unittest.TestCase):
    @patch("backend.app.services.clinical_trials_service.requests.get")
    def test_trends_summarize_and_label_a_bounded_recent_sample(self, get):
        get.return_value = Mock(
            status_code=200,
            json=lambda: {
                "totalCount": 24000,
                "studies": [
                    study("NCT00000002", "2025-03-14", "RECRUITING", "PHASE2", ["Lung Cancer", "Cancer"]),
                    study("NCT00000001", "2025-02-02", "COMPLETED", "PHASE2", ["Lung Cancer"]),
                    {"protocolSection": {}},
                ],
            },
        )

        result = ClinicalTrialsService().get_cancer_trends()

        self.assertEqual(result["sample_size"], 2)
        self.assertEqual(result["total_registry_matches"], 24000)
        self.assertEqual(result["recruiting_or_active_count"], 1)
        self.assertEqual(result["updates_by_month"], [
            {"month": "2025-02", "count": 1},
            {"month": "2025-03", "count": 1},
        ])
        self.assertEqual(result["common_listed_conditions"][0], {"condition": "Lung Cancer", "count": 2})
        self.assertTrue(result["notice"].startswith("Snapshot of at most 100 records"))
        self.assertEqual(result["recent_studies"][0]["nct_id"], "NCT00000002")

        params = get.call_args.kwargs["params"]
        self.assertEqual(params["query.cond"], "cancer")
        self.assertEqual(params["pageSize"], "100")
        self.assertEqual(params["sort"], "LastUpdatePostDate:desc")
        self.assertEqual(params["countTotal"], "true")
        self.assertLessEqual(len(result["recent_studies"]), 10)

    @patch("backend.app.services.clinical_trials_service.requests.get")
    def test_trends_reject_empty_usable_sample(self, get):
        get.return_value = Mock(status_code=200, json=lambda: {"studies": [{"protocolSection": {}}]})

        with self.assertRaisesRegex(RuntimeError, "no usable cancer study records"):
            ClinicalTrialsService().get_cancer_trends()

    @patch("backend.app.services.clinical_trials_service.requests.get")
    def test_trends_surfaces_upstream_connection_failure(self, get):
        get.side_effect = requests.ConnectionError("offline")

        with self.assertRaisesRegex(RuntimeError, "Could not connect"):
            ClinicalTrialsService().get_cancer_trends()


if __name__ == "__main__":
    unittest.main()
