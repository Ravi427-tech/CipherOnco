from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests


CLINICAL_TRIALS_API = "https://clinicaltrials.gov/api/v2/studies"
CLINICAL_TRIALS_STUDY_URL = "https://clinicaltrials.gov/study/"


class ClinicalTrialsService:
    TREND_SAMPLE_SIZE = 100

    @staticmethod
    def _fetch_payload(params: Dict[str, str]) -> Dict[str, Any]:
        try:
            response = requests.get(
                CLINICAL_TRIALS_API,
                params=params,
                timeout=(3.05, 15),
            )
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as error:
            raise RuntimeError("ClinicalTrials.gov did not respond in time. Please try again.") from error
        except requests.exceptions.JSONDecodeError as error:
            raise RuntimeError("ClinicalTrials.gov returned an unreadable response.") from error
        except requests.RequestException as error:
            raise RuntimeError("Could not connect to the ClinicalTrials.gov public API.") from error
        except ValueError as error:
            raise RuntimeError("ClinicalTrials.gov returned an unreadable response.") from error
        if not isinstance(payload, dict):
            raise RuntimeError("ClinicalTrials.gov returned an unexpected response format.")
        return payload

    @staticmethod
    def _map_study(study: Any) -> Dict[str, Any] | None:
        if not isinstance(study, dict):
            return None
        protocol = study.get("protocolSection", {})
        if not isinstance(protocol, dict):
            return None
        identity = protocol.get("identificationModule", {})
        status = protocol.get("statusModule", {})
        design = protocol.get("designModule", {})
        description = protocol.get("descriptionModule", {})
        conditions = protocol.get("conditionsModule", {})
        sections = (identity, status, design, description, conditions)
        if any(not isinstance(section, dict) for section in sections):
            return None
        nct_id = identity.get("nctId")
        title = identity.get("briefTitle")
        if not isinstance(nct_id, str) or not isinstance(title, str):
            return None
        update_date = status.get("lastUpdatePostDateStruct")
        phases = design.get("phases")
        condition_names = conditions.get("conditions")
        summary = description.get("briefSummary")
        overall_status = status.get("overallStatus")
        study_type = design.get("studyType")
        return {
            "nct_id": nct_id,
            "title": title,
            "url": f"{CLINICAL_TRIALS_STUDY_URL}{nct_id}",
            "overall_status": overall_status if isinstance(overall_status, str) else "Not reported",
            "last_update": (
                update_date.get("date")
                if isinstance(update_date, dict) and isinstance(update_date.get("date"), str)
                else None
            ),
            "study_type": study_type if isinstance(study_type, str) else "Not reported",
            "phases": [phase for phase in phases if isinstance(phase, str)] if isinstance(phases, list) else [],
            "conditions": (
                [condition for condition in condition_names if isinstance(condition, str)][:8]
                if isinstance(condition_names, list)
                else []
            ),
            "summary": summary[:700] if isinstance(summary, str) else "",
        }

    def search(self, condition: str, page_size: int = 10) -> Dict[str, Any]:
        payload = self._fetch_payload({
            "format": "json",
            "pageSize": str(page_size),
            "query.cond": condition,
            "countTotal": "true",
        })
        studies: List[Dict[str, Any]] = []
        raw_studies = payload.get("studies", [])
        if not isinstance(raw_studies, list):
            raise RuntimeError("ClinicalTrials.gov returned an unexpected study-list format.")
        for study in raw_studies:
            record = self._map_study(study)
            if record is not None:
                studies.append(record)

        return {
            "condition": condition,
            "total_count": payload.get("totalCount"),
            "studies": studies,
            "source": "ClinicalTrials.gov API v2",
            "source_url": "https://clinicaltrials.gov/",
            "notice": (
                "Search results are registry records, not recommendations or confirmation of "
                "eligibility. Verify each study’s current details with the study team."
            ),
        }

    def get_cancer_trends(self) -> Dict[str, Any]:
        """Summarize the latest-updated cancer registry sample, not the whole registry."""
        payload = self._fetch_payload({
            "format": "json",
            "pageSize": str(self.TREND_SAMPLE_SIZE),
            "query.cond": "cancer",
            "countTotal": "true",
            "sort": "LastUpdatePostDate:desc",
        })
        raw_studies = payload.get("studies", [])
        if not isinstance(raw_studies, list):
            raise RuntimeError("ClinicalTrials.gov returned an unexpected study-list format.")
        studies = [
            record
            for study in raw_studies
            if (record := self._map_study(study)) is not None
        ]
        if not studies:
            raise RuntimeError("ClinicalTrials.gov returned no usable cancer study records for the trend sample.")

        statuses = Counter(record["overall_status"] for record in studies)
        study_types = Counter(record["study_type"] for record in studies)
        phases = Counter(
            phase
            for record in studies
            for phase in record["phases"]
        )
        conditions = Counter(
            condition
            for record in studies
            for condition in record["conditions"]
        )
        updates_by_month: Counter[str] = Counter()
        dates = []
        for record in studies:
            last_update = record["last_update"]
            if not isinstance(last_update, str):
                continue
            try:
                update_date = datetime.strptime(last_update[:10], "%Y-%m-%d").date()
            except ValueError:
                continue
            dates.append(update_date.isoformat())
            updates_by_month[update_date.strftime("%Y-%m")] += 1

        recruitment_statuses = {
            "RECRUITING",
            "NOT_YET_RECRUITING",
            "ENROLLING_BY_INVITATION",
            "ACTIVE_NOT_RECRUITING",
        }
        recent_studies = sorted(
            studies,
            key=lambda record: record["last_update"] or "",
            reverse=True,
        )[:10]
        return {
            "topic": "Cancer clinical trial registry activity",
            "total_registry_matches": payload.get("totalCount"),
            "sample_size": len(studies),
            "sample_limit": self.TREND_SAMPLE_SIZE,
            "sample_basis": "The latest-updated records returned by the public registry's cancer condition query.",
            "observed_update_date_range": {
                "from": min(dates) if dates else None,
                "to": max(dates) if dates else None,
            },
            "updates_by_month": [
                {"month": month, "count": count}
                for month, count in sorted(updates_by_month.items())
            ],
            "recruitment_status_counts": dict(sorted(statuses.items())),
            "recruiting_or_active_count": sum(
                count for status, count in statuses.items() if status in recruitment_statuses
            ),
            "study_type_counts": dict(sorted(study_types.items())),
            "phase_counts": dict(sorted(phases.items())),
            "common_listed_conditions": [
                {"condition": condition, "count": count}
                for condition, count in conditions.most_common(10)
            ],
            "recent_studies": recent_studies,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "source": "ClinicalTrials.gov API v2",
            "source_url": "https://clinicaltrials.gov/",
            "notice": (
                f"Snapshot of at most {self.TREND_SAMPLE_SIZE} records sorted by registry last-update date, "
                "not a census of all cancer trials or a measure of scientific popularity, efficacy, or quality. "
                "Registry statuses and dates can change; confirm details in each linked record. "
                "This summary does not determine patient eligibility or recommend a study."
            ),
        }


clinical_trials_service = ClinicalTrialsService()
