from email import policy
from email.parser import BytesParser
from typing import Any
from urllib.parse import quote, urljoin, urlparse

import requests

from backend.app.core.config import settings

REQUEST_TIMEOUT = (5, 30)
MAX_DICOM_INSTANCE_BYTES = 100 * 1024 * 1024
MAX_SERIES_INSTANCES = 250
DICOM_MEDIA_ACCEPT = 'multipart/related; type="application/dicom"'


class PacsNotConfiguredError(Exception):
    pass


class PacsUpstreamError(Exception):
    pass


class PacsResourceLimitError(Exception):
    pass


def dicom_value(item: dict[str, Any], tag: str, default: Any = None) -> Any:
    attribute = item.get(tag)
    if not isinstance(attribute, dict):
        return default
    value = attribute.get("Value")
    if isinstance(value, list):
        return value[0] if value else default
    return default


class DicomWebClient:
    def __init__(self) -> None:
        base_url = settings.PACS_DICOMWEB_URL.strip()
        if not base_url:
            raise PacsNotConfiguredError("No DICOMweb PACS URL is configured.")
        try:
            parsed_url = urlparse(base_url)
        except ValueError as error:
            raise PacsNotConfiguredError("The DICOMweb PACS URL is invalid.") from error
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.netloc
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise PacsNotConfiguredError("The DICOMweb PACS URL is invalid or contains credentials.")
        if parsed_url.scheme == "http" and parsed_url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise PacsNotConfiguredError("A remote DICOMweb PACS URL must use HTTPS.")
        self.base_url = base_url.rstrip("/") + "/"
        self.headers = {"Accept": "application/dicom+json, application/json"}
        has_basic_auth = bool(settings.PACS_DICOMWEB_USERNAME or settings.PACS_DICOMWEB_PASSWORD)
        if settings.PACS_DICOMWEB_BEARER_TOKEN and has_basic_auth:
            raise PacsNotConfiguredError("Configure bearer-token auth or basic auth, not both.")
        if settings.PACS_DICOMWEB_BEARER_TOKEN:
            self.headers["Authorization"] = f"Bearer {settings.PACS_DICOMWEB_BEARER_TOKEN}"
        self.auth = None
        if has_basic_auth:
            if not settings.PACS_DICOMWEB_USERNAME or not settings.PACS_DICOMWEB_PASSWORD:
                raise PacsNotConfiguredError("Both PACS basic-auth username and password are required.")
            self.auth = (
                settings.PACS_DICOMWEB_USERNAME,
                settings.PACS_DICOMWEB_PASSWORD,
            )

    def _get(self, path: str, *, params: dict[str, str] | None = None, accept: str | None = None) -> requests.Response:
        headers = dict(self.headers)
        if accept:
            headers["Accept"] = accept
        try:
            response = requests.get(
                urljoin(self.base_url, path.lstrip("/")),
                params=params,
                headers=headers,
                auth=self.auth,
                timeout=REQUEST_TIMEOUT,
                stream=bool(accept),
                allow_redirects=False,
            )
        except requests.RequestException as error:
            raise PacsUpstreamError("Could not connect to the configured PACS.") from error
        if response.status_code == 404:
            response.close()
            return response
        if not response.ok:
            response.close()
            raise PacsUpstreamError("The PACS rejected the DICOMweb request.")
        return response

    @staticmethod
    def _metadata(response: requests.Response) -> list[dict[str, Any]]:
        if response.status_code == 404:
            return []
        try:
            value = response.json()
        except (ValueError, requests.exceptions.JSONDecodeError) as error:
            raise PacsUpstreamError("The PACS returned invalid DICOM JSON.") from error
        if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
            raise PacsUpstreamError("The PACS returned an unexpected DICOMweb response.")
        return value

    def list_studies(
        self,
        patient_id: str,
        patient_name: str | None = None,
        study_uid: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {"PatientID": patient_id}
        if study_uid:
            params["StudyInstanceUID"] = study_uid
        records = self._query_studies(params)

        if not records and patient_name:
            name_params = {"PatientName": patient_name}
            if study_uid:
                name_params["StudyInstanceUID"] = study_uid
            name_records = self._query_studies(name_params)
            normalized_name = sorted(patient_name.replace("^", " ").casefold().split())
            records = [
                item for item in name_records
                if sorted(str(dicom_value(item, "00100010", "")).replace("^", " ").casefold().split()) == normalized_name
                and dicom_value(item, "00100020") in (None, "", patient_id)
            ]

        studies = []
        for record in records:
            record_study_uid = dicom_value(record, "0020000D")
            if not isinstance(record_study_uid, str) or not record_study_uid:
                continue
            studies.append({
                "study_instance_uid": record_study_uid,
                "study_date": dicom_value(record, "00080020"),
                "description": dicom_value(record, "00081030"),
                "modalities": dicom_value(record, "00080061"),
                "accession_number": dicom_value(record, "00080050"),
                "series_count": dicom_value(record, "00201206"),
                "patient_name": dicom_value(record, "00100010"),
            })
        return studies

    def _query_studies(self, params: dict[str, str]) -> list[dict[str, Any]]:
        records = []
        page_size = 100
        for offset in range(0, 10000, page_size):
            page_params = {**params, "limit": str(page_size), "offset": str(offset)}
            response = self._get("studies", params=page_params)
            try:
                page = self._metadata(response)
            finally:
                response.close()
            records.extend(page)
            if len(page) < page_size:
                return records
        raise PacsResourceLimitError("The PACS returned more than 10,000 matching studies.")

    def list_series(self, patient_id: str, study_uid: str) -> list[dict[str, Any]]:
        studies = self.list_studies(patient_id, study_uid=study_uid)
        if not any(study["study_instance_uid"] == study_uid for study in studies):
            return []
        response = self._get(f"studies/{quote(study_uid, safe='')}/series")
        try:
            records = self._metadata(response)
        finally:
            response.close()
        series = []
        for record in records:
            series_uid = dicom_value(record, "0020000E")
            if not isinstance(series_uid, str) or not series_uid:
                continue
            series.append({
                "series_instance_uid": series_uid,
                "modality": dicom_value(record, "00080060"),
                "description": dicom_value(record, "0008103E"),
                "instance_count": dicom_value(record, "00201209"),
            })
        return series

    def list_instances(self, patient_id: str, study_uid: str, series_uid: str) -> list[dict[str, Any]]:
        if not any(item["series_instance_uid"] == series_uid for item in self.list_series(patient_id, study_uid)):
            return []
        response = self._get(
            f"studies/{quote(study_uid, safe='')}/series/{quote(series_uid, safe='')}/instances",
            params={"limit": str(MAX_SERIES_INSTANCES + 1)},
        )
        try:
            records = self._metadata(response)
        finally:
            response.close()
        if len(records) > MAX_SERIES_INSTANCES:
            raise PacsResourceLimitError(
                f"This series exceeds the viewer limit of {MAX_SERIES_INSTANCES} instances."
            )
        instances = []
        for record in records:
            instance_uid = dicom_value(record, "00080018")
            if isinstance(instance_uid, str) and instance_uid:
                instances.append({
                    "sop_instance_uid": instance_uid,
                    "instance_number": dicom_value(record, "00200013"),
                })
        return instances

    def retrieve_instance(
        self,
        patient_id: str,
        study_uid: str,
        series_uid: str,
        instance_uid: str,
    ) -> bytes | None:
        studies = self.list_studies(patient_id, study_uid=study_uid)
        if not any(study["study_instance_uid"] == study_uid for study in studies):
            return None
        instance_path = "studies/{}/series/{}/instances/{}".format(
            quote(study_uid, safe=""),
            quote(series_uid, safe=""),
            quote(instance_uid, safe=""),
        )
        metadata_response = self._get(instance_path)
        try:
            metadata = self._metadata(metadata_response)
        finally:
            metadata_response.close()
        if not any(dicom_value(item, "00080018") == instance_uid for item in metadata):
            return None
        response = self._get(instance_path, accept=DICOM_MEDIA_ACCEPT)
        if response.status_code == 404:
            return None
        try:
            content_type = response.headers.get("Content-Type", "")
            content = bytearray()
            try:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    content.extend(chunk)
                    if len(content) > MAX_DICOM_INSTANCE_BYTES + 1024 * 1024:
                        raise PacsUpstreamError("The DICOM instance exceeds the 100 MB transfer limit.")
            except requests.RequestException as error:
                raise PacsUpstreamError("Could not retrieve the DICOM instance from PACS.") from error
            payload = bytes(content)
            if content_type.lower().startswith("multipart/"):
                message = BytesParser(policy=policy.default).parsebytes(
                    b"Content-Type: " + content_type.encode("ascii", "strict") +
                    b"\r\nMIME-Version: 1.0\r\n\r\n" + payload
                )
                parts = list(message.iter_parts())
                if len(parts) != 1:
                    raise PacsUpstreamError("The PACS returned an unexpected DICOM multipart response.")
                content = parts[0].get_payload(decode=True)
            elif content_type.lower().startswith(("application/dicom", "application/octet-stream")):
                content = payload
            else:
                raise PacsUpstreamError("The PACS did not return a DICOM instance.")
            if not content:
                raise PacsUpstreamError("The PACS returned an empty DICOM instance.")
            if len(content) > MAX_DICOM_INSTANCE_BYTES:
                raise PacsUpstreamError("The DICOM instance exceeds the 100 MB transfer limit.")
            return content
        finally:
            response.close()
