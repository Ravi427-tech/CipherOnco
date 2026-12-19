from collections.abc import Callable, Sequence
import io
from typing import Any
from urllib.parse import urlparse

import numpy as np
import requests
from PIL import Image, ImageOps
from phe import paillier

from federated.benchmark import CLASS_NAMES, FEATURE_COUNT, _train


MODEL_PARAMETER_COUNT = (FEATURE_COUNT + 1) * len(CLASS_NAMES)


def extract_brain_mri_training_features(image_bytes: bytes) -> np.ndarray:
    """Derive the fixed 12-value research feature vector from one site-local MRI preview."""
    if not image_bytes:
        raise ValueError("A non-empty site-local image is required.")
    try:
        with Image.open(io.BytesIO(image_bytes)) as source:
            grayscale = ImageOps.grayscale(source)
            grayscale.thumbnail((128, 128), Image.Resampling.LANCZOS)
            pixels = np.asarray(grayscale, dtype=np.float64) / 255.0
    except (OSError, ValueError) as error:
        raise ValueError("The site-local scan preview is not a supported image.") from error
    if pixels.ndim != 2 or min(pixels.shape) < 2 or not np.isfinite(pixels).all():
        raise ValueError("The site-local scan preview has invalid pixel data.")

    height, width = pixels.shape
    center = pixels[height // 4:(3 * height) // 4, width // 4:(3 * width) // 4]
    border_mask = np.ones(pixels.shape, dtype=bool)
    border_mask[height // 4:(3 * height) // 4, width // 4:(3 * width) // 4] = False
    features = np.asarray(
        [
            pixels.mean(),
            pixels.std(),
            *np.quantile(pixels, [0.1, 0.25, 0.5, 0.75, 0.9]).tolist(),
            np.mean(pixels <= 0.1),
            np.mean(pixels >= 0.9),
            np.abs(np.diff(pixels, axis=1)).mean(),
            np.abs(np.diff(pixels, axis=0)).mean(),
            center.mean() - pixels[border_mask].mean(),
        ],
        dtype=np.float64,
    )
    if features.shape != (FEATURE_COUNT,) or not np.isfinite(features).all():
        raise ValueError("Could not derive a valid local feature vector from the scan.")
    return features


def create_confirmed_scan_training_adapter(
    load_confirmed_scans: Callable[[], Sequence[dict[str, Any]]],
    *,
    local_epochs: int = 3,
    minimum_local_examples: int = 20,
) -> Callable[[str, Sequence[float]], tuple[Sequence[float], int]]:
    """Build a site-local adapter from confirmed scan records without exporting images or labels."""
    if type(local_epochs) is not int or not 1 <= local_epochs <= 10:
        raise ValueError("Local training epochs must be between 1 and 10.")
    if type(minimum_local_examples) is not int or not 1 <= minimum_local_examples <= 100000:
        raise ValueError("Minimum local examples must be between 1 and 100000.")

    def train_confirmed_scans(
        task_id: str,
        initial_parameters: Sequence[float],
    ) -> tuple[Sequence[float], int]:
        if task_id != "brain_mri_classification":
            raise ValueError("Confirmed scan training supports the brain MRI classification task only.")
        if len(initial_parameters) != MODEL_PARAMETER_COUNT:
            raise ValueError(
                f"Brain MRI classification requires exactly {MODEL_PARAMETER_COUNT} global parameters."
            )
        records = list(load_confirmed_scans())
        if len(records) < minimum_local_examples:
            raise ValueError(
                f"Local training requires at least {minimum_local_examples} doctor-confirmed scans; "
                f"found {len(records)}."
            )

        features: list[np.ndarray] = []
        labels: list[int] = []
        label_indices = {name: index for index, name in enumerate(CLASS_NAMES)}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError("The local scan loader returned a malformed record.")
            label = record.get("label")
            image_bytes = record.get("image_bytes")
            if label not in label_indices or not isinstance(image_bytes, bytes):
                raise ValueError("Each local training scan requires a valid confirmed label and image bytes.")
            features.append(extract_brain_mri_training_features(image_bytes))
            labels.append(label_indices[label])
        if len(features) < 2:
            raise ValueError("At least two doctor-confirmed scans are required for local training.")

        initial = np.asarray(initial_parameters, dtype=np.float64)
        if not np.isfinite(initial).all():
            raise ValueError("The coordinator supplied invalid model parameters.")
        parameters = initial.reshape(FEATURE_COUNT + 1, len(CLASS_NAMES))
        updated = _train(
            np.stack(features),
            np.asarray(labels, dtype=np.int64),
            parameters,
            local_epochs,
        )
        return updated.reshape(-1).tolist(), len(features)

    return train_confirmed_scans


def _serialize_ciphertext(value: paillier.EncryptedNumber) -> dict[str, Any]:
    return {
        "ciphertext": str(value.ciphertext()),
        "exponent": value.exponent,
    }


def encrypt_local_parameters(
    public_key_n: str,
    local_parameters: Sequence[float],
    local_example_count: int,
    minimum_local_examples: int,
) -> dict[str, Any]:
    if type(minimum_local_examples) is not int or not 1 <= minimum_local_examples <= 100000:
        raise ValueError("Configured minimum local examples must be between 1 and 100000.")
    if type(local_example_count) is not int or local_example_count < minimum_local_examples:
        raise ValueError(f"Local training requires at least {minimum_local_examples} examples.")
    if local_example_count > 100000:
        raise ValueError("Local example count exceeds the configured bound.")
    parameters = list(local_parameters)
    if not parameters or any(
        isinstance(value, bool) or not isinstance(value, (int, float)) for value in parameters
    ):
        raise ValueError("Local model parameters must be a non-empty numeric sequence.")

    public_key = paillier.PaillierPublicKey(n=int(public_key_n))
    encrypted_weighted_parameters = []
    for parameter in parameters:
        parameter = float(parameter)
        if not -1_000_000 <= parameter <= 1_000_000:
            raise ValueError("Local model parameter exceeds the allowed numeric bound.")
        encrypted_weighted_parameters.append(
            _serialize_ciphertext(public_key.encrypt(parameter * local_example_count))
        )
    return {
        "encrypted_parameters": encrypted_weighted_parameters,
        "encrypted_example_count": _serialize_ciphertext(public_key.encrypt(local_example_count)),
    }


def run_site_round(
    coordinator_url: str,
    round_id: str,
    site_id: str,
    site_token: str,
    local_training_adapter: Callable[[str, Sequence[float]], tuple[Sequence[float], int]],
) -> dict[str, Any]:
    """Fetch a task/model contract, train via the site-owned adapter, and send ciphertexts only."""
    parsed_url = urlparse(coordinator_url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise ValueError("Federated site clients require an HTTPS coordinator URL.")
    if not site_id or not site_token:
        raise ValueError("A provisioned site ID and token are required.")

    headers = {
        "X-FL-Site-ID": site_id,
        "X-FL-Site-Token": site_token,
    }
    base_url = coordinator_url.rstrip("/")
    config_response = requests.get(
        f"{base_url}/rounds/{round_id}/config",
        headers=headers,
        timeout=(5, 30),
        allow_redirects=False,
    )
    config_response.raise_for_status()
    if not 200 <= config_response.status_code < 300:
        raise RuntimeError("Coordinator returned a redirect or non-success response for round configuration.")
    config = config_response.json()

    local_parameters, local_example_count = local_training_adapter(
        config["task_id"],
        config["initial_parameters"],
    )
    if len(local_parameters) != len(config["initial_parameters"]):
        raise ValueError("Local model adapter returned a parameter vector with the wrong shape.")
    update = encrypt_local_parameters(
        config["public_key_n"],
        local_parameters,
        local_example_count,
        config["minimum_local_examples"],
    )
    response = requests.post(
        f"{base_url}/rounds/{round_id}/updates",
        headers=headers,
        json=update,
        timeout=(5, 60),
        allow_redirects=False,
    )
    response.raise_for_status()
    if not 200 <= response.status_code < 300:
        raise RuntimeError("Coordinator returned a redirect or non-success response for the encrypted update.")
    return response.json()
