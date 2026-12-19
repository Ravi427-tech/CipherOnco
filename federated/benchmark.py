import hashlib
import json
import platform
from pathlib import Path
from typing import Any

import numpy as np


CLASS_NAMES = ("No Tumor", "Glioma", "Meningioma", "Pituitary")
SITE_NAMES = ("Synthetic Site A", "Synthetic Site B", "Synthetic Site C", "Synthetic Held-out Site")
DATA_SEED = 20261009
FEATURE_COUNT = 12
SUBJECTS_PER_SITE = 120
ROWS_PER_SUBJECT = 2
SITE_TRAINING_COUNT = 3


def _make_synthetic_data(seed: int) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    class_centers = rng.normal(0.0, 0.7, size=(len(CLASS_NAMES), FEATURE_COUNT))
    site_offsets = rng.normal(0.0, 0.35, size=(len(SITE_NAMES), FEATURE_COUNT))
    clients: list[dict[str, Any]] = []
    dataset_hasher = hashlib.sha256()

    for site_index, site_name in enumerate(SITE_NAMES):
        if site_index < SITE_TRAINING_COUNT:
            class_probabilities = rng.dirichlet(np.full(len(CLASS_NAMES), 0.45))
        else:
            class_probabilities = np.full(len(CLASS_NAMES), 1 / len(CLASS_NAMES))

        patient_labels = rng.choice(
            len(CLASS_NAMES),
            size=SUBJECTS_PER_SITE,
            p=class_probabilities,
        )
        site_features = []
        site_labels = []
        patient_ids = []
        for patient_index, label in enumerate(patient_labels):
            patient_mean = class_centers[label] + site_offsets[site_index]
            for _ in range(ROWS_PER_SUBJECT):
                site_features.append(patient_mean + rng.normal(0.0, 0.85, size=FEATURE_COUNT))
                site_labels.append(int(label))
                patient_ids.append(f"synthetic-site-{site_index}-subject-{patient_index}")

        features = np.asarray(site_features, dtype=np.float64)
        labels = np.asarray(site_labels, dtype=np.int64)
        site_ids = np.asarray(patient_ids)
        dataset_hasher.update(site_name.encode("utf-8"))
        dataset_hasher.update(features.tobytes())
        dataset_hasher.update(labels.tobytes())
        dataset_hasher.update(site_ids.tobytes())
        clients.append(
            {
                "site_name": site_name,
                "features": features,
                "labels": labels,
                "patient_ids": site_ids,
                "class_counts": np.bincount(labels, minlength=len(CLASS_NAMES)),
            }
        )

    return {
        "clients": clients[:SITE_TRAINING_COUNT],
        "holdout": clients[-1],
        "dataset_sha256": dataset_hasher.hexdigest(),
    }


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=1, keepdims=True)
    exponentials = np.exp(shifted)
    return exponentials / np.sum(exponentials, axis=1, keepdims=True)


def _train(
    features: np.ndarray,
    labels: np.ndarray,
    parameters: np.ndarray,
    epochs: int,
    proximal_reference: np.ndarray | None = None,
    proximal_strength: float = 0.0,
) -> np.ndarray:
    design = np.column_stack((features, np.ones(len(features))))
    one_hot = np.eye(len(CLASS_NAMES), dtype=np.float64)[labels]
    current = parameters.copy()

    for _ in range(epochs):
        probabilities = _softmax(design @ current)
        gradient = design.T @ (probabilities - one_hot) / len(labels)
        gradient[:-1] += 0.002 * current[:-1]
        if proximal_reference is not None and proximal_strength:
            gradient += proximal_strength * (current - proximal_reference)
        current -= 0.3 * gradient
    return current


def _evaluate(
    features: np.ndarray,
    labels: np.ndarray,
    parameters: np.ndarray,
) -> dict[str, Any]:
    design = np.column_stack((features, np.ones(len(features))))
    predictions = np.argmax(_softmax(design @ parameters), axis=1)
    confusion = np.zeros((len(CLASS_NAMES), len(CLASS_NAMES)), dtype=np.int64)
    np.add.at(confusion, (labels, predictions), 1)
    true_positive = np.diag(confusion).astype(np.float64)
    recall = true_positive / np.maximum(confusion.sum(axis=1), 1)
    precision = true_positive / np.maximum(confusion.sum(axis=0), 1)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-12)
    return {
        "macro_f1": float(np.mean(f1)),
        "accuracy": float(np.trace(confusion) / max(confusion.sum(), 1)),
        "per_class_recall": recall.tolist(),
        "confusion_matrix": confusion.tolist(),
    }


def _hash_parameters(parameters: np.ndarray) -> str:
    canonical = np.asarray(parameters, dtype="<f8").round(10).tobytes()
    return hashlib.sha256(canonical).hexdigest()


def _summarize_runs(runs: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = ("macro_f1", "accuracy")
    result: dict[str, Any] = {}
    for metric in metrics:
        values = np.asarray([run[metric] for run in runs], dtype=np.float64)
        result[metric] = {"mean": float(values.mean()), "std": float(values.std(ddof=0))}
    recall_values = np.asarray([run["per_class_recall"] for run in runs], dtype=np.float64)
    confusion_values = np.asarray([run["confusion_matrix"] for run in runs], dtype=np.float64)
    result["per_class_recall"] = {
        name: float(recall_values[:, index].mean())
        for index, name in enumerate(CLASS_NAMES)
    }
    result["mean_confusion_matrix"] = confusion_values.mean(axis=0).tolist()
    result["model_sha256_by_repeat"] = [run["model_sha256"] for run in runs]
    return result


def run_brain_mri_benchmark(
    repeats: int = 3,
    rounds: int = 12,
    local_epochs: int = 3,
) -> dict[str, Any]:
    """Compare research baselines on a deterministic, explicitly synthetic dataset."""
    if type(repeats) is not int or not 1 <= repeats <= 10:
        raise ValueError("Repeats must be between 1 and 10.")
    if type(rounds) is not int or not 2 <= rounds <= 30:
        raise ValueError("Rounds must be between 2 and 30.")
    if type(local_epochs) is not int or not 1 <= local_epochs <= 10:
        raise ValueError("Local epochs must be between 1 and 10.")
    if repeats * rounds * local_epochs > 360:
        raise ValueError("The benchmark training budget is too large; keep repeats × rounds × local epochs at or below 360.")

    method_runs: dict[str, list[dict[str, Any]]] = {
        "local_only": [],
        "fedavg": [],
        "fedprox": [],
        "centralized_reference": [],
    }
    effective_epochs = rounds * local_epochs
    cohort_runs: list[dict[str, Any]] = []

    for repeat in range(repeats):
        dataset_seed = DATA_SEED + repeat
        data = _make_synthetic_data(dataset_seed)
        training_sites = data["clients"]
        holdout = data["holdout"]
        training_patient_ids = {
            patient_id
            for client in training_sites
            for patient_id in client["patient_ids"].tolist()
        }
        holdout_patient_ids = set(holdout["patient_ids"].tolist())
        if training_patient_ids.intersection(holdout_patient_ids):
            raise RuntimeError("Patient-group leakage detected between training sites and held-out site.")
        if any(len(np.unique(client["patient_ids"])) != SUBJECTS_PER_SITE for client in training_sites):
            raise RuntimeError("Synthetic patient grouping validation failed.")
        if len(np.unique(holdout["patient_ids"])) != SUBJECTS_PER_SITE:
            raise RuntimeError("Held-out site patient grouping validation failed.")

        all_training_features = np.concatenate([client["features"] for client in training_sites])
        all_training_labels = np.concatenate([client["labels"] for client in training_sites])
        initialization_seed = DATA_SEED + 10000 + repeat
        rng = np.random.default_rng(initialization_seed)
        initial = rng.normal(0.0, 0.01, size=(FEATURE_COUNT + 1, len(CLASS_NAMES)))
        cohort_runs.append(
            {
                "repeat": repeat + 1,
                "dataset_seed": dataset_seed,
                "initialization_seed": initialization_seed,
                "dataset_sha256": data["dataset_sha256"],
                "patient_group_split_verified": True,
                "training_sites": [
                    {
                        "site_name": client["site_name"],
                        "synthetic_subjects": SUBJECTS_PER_SITE,
                        "rows": len(client["labels"]),
                        "class_counts": {
                            CLASS_NAMES[index]: int(count)
                            for index, count in enumerate(client["class_counts"])
                        },
                    }
                    for client in training_sites
                ],
                "held_out_site": {
                    "site_name": holdout["site_name"],
                    "synthetic_subjects": SUBJECTS_PER_SITE,
                    "rows": len(holdout["labels"]),
                },
            }
        )

        local_parameters = [
            _train(client["features"], client["labels"], initial, effective_epochs)
            for client in training_sites
        ]
        local_scores = [
            _evaluate(holdout["features"], holdout["labels"], parameters)
            for parameters in local_parameters
        ]
        mean_local = {
            key: float(np.mean([score[key] for score in local_scores]))
            for key in ("macro_f1", "accuracy")
        }
        local_recall = np.mean(
            np.asarray([score["per_class_recall"] for score in local_scores]),
            axis=0,
        )
        local_confusion = np.mean(
            np.asarray([score["confusion_matrix"] for score in local_scores]),
            axis=0,
        )
        method_runs["local_only"].append(
            {
                **mean_local,
                "per_class_recall": local_recall.tolist(),
                "confusion_matrix": local_confusion.tolist(),
                "dataset_seed": dataset_seed,
                "initialization_seed": initialization_seed,
                "model_sha256": hashlib.sha256(
                    "".join(_hash_parameters(parameters) for parameters in local_parameters).encode("ascii")
                ).hexdigest(),
            }
        )

        global_models: dict[str, np.ndarray] = {}
        for method, proximal_strength in (("fedavg", 0.0), ("fedprox", 0.05)):
            global_parameters = initial.copy()
            for _ in range(rounds):
                client_parameters = []
                client_weights = []
                for client in training_sites:
                    updated = _train(
                        client["features"],
                        client["labels"],
                        global_parameters,
                        local_epochs,
                        proximal_reference=global_parameters,
                        proximal_strength=proximal_strength,
                    )
                    client_parameters.append(updated)
                    client_weights.append(len(client["labels"]))
                global_parameters = np.average(
                    np.stack(client_parameters),
                    axis=0,
                    weights=np.asarray(client_weights, dtype=np.float64),
                )
            global_models[method] = global_parameters
            evaluation = _evaluate(holdout["features"], holdout["labels"], global_parameters)
            method_runs[method].append(
                {
                    **evaluation,
                    "dataset_seed": dataset_seed,
                    "initialization_seed": initialization_seed,
                    "model_sha256": _hash_parameters(global_parameters),
                }
            )

        central_parameters = _train(
            all_training_features,
            all_training_labels,
            initial,
            effective_epochs,
        )
        central_evaluation = _evaluate(holdout["features"], holdout["labels"], central_parameters)
        method_runs["centralized_reference"].append(
            {
                **central_evaluation,
                "dataset_seed": dataset_seed,
                "initialization_seed": initialization_seed,
                "model_sha256": _hash_parameters(central_parameters),
            }
        )

    source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    config = {
        "dataset_seed_base": DATA_SEED,
        "dataset_seeds": [run["dataset_seed"] for run in cohort_runs],
        "initialization_seeds": [run["initialization_seed"] for run in cohort_runs],
        "repeats": repeats,
        "federated_rounds": rounds,
        "local_epochs_per_round": local_epochs,
        "local_epochs_total": effective_epochs,
        "repeat_variation": "Each repeat regenerates synthetic subjects and site distributions and uses an independent model initialization seed.",
        "training_sites": list(SITE_NAMES[:SITE_TRAINING_COUNT]),
        "held_out_site": SITE_NAMES[-1],
        "non_iid": "Each synthetic training site samples a different class mixture and feature/site shift.",
        "optimizer": "Full-batch gradient descent with fixed learning rate 0.3 and L2 coefficient 0.002.",
        "fedprox_mu": 0.05,
        "sample_weighted_aggregation": True,
        "python_version": platform.python_version(),
        "numpy_version": np.__version__,
    }
    config_hash = hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    cohort_digest = hashlib.sha256(
        "".join(run["dataset_sha256"] for run in cohort_runs).encode("ascii")
    ).hexdigest()
    return {
        "task_id": "brain_mri_classification",
        "status": "completed",
        "synthetic_only": True,
        "dataset": {
            "name": "CareAI generated synthetic four-class feature benchmark",
            "source": "Deterministic local generator; no external download or patient records.",
            "seed_base": DATA_SEED,
            "independent_dataset_cohorts": repeats,
            "dataset_sha256": cohort_digest,
            "dataset_sha256_by_repeat": [run["dataset_sha256"] for run in cohort_runs],
            "cohorts_by_repeat": cohort_runs,
            "feature_count": FEATURE_COUNT,
            "class_names": list(CLASS_NAMES),
            "rows_per_site": SUBJECTS_PER_SITE * ROWS_PER_SUBJECT,
            "synthetic_subjects_per_site": SUBJECTS_PER_SITE,
            "training_sites": cohort_runs[0]["training_sites"],
            "held_out_site": {
                "site_name": SITE_NAMES[-1],
                "synthetic_subjects": SUBJECTS_PER_SITE,
                "rows": SUBJECTS_PER_SITE * ROWS_PER_SUBJECT,
            },
            "patient_group_split_verified": True,
        },
        "configuration": config,
        "configuration_sha256": config_hash,
        "benchmark_source_sha256": source_hash,
        "metrics": {
            method: _summarize_runs(runs)
            for method, runs in method_runs.items()
        },
        "model_card": {
            "intended_use": "Teaching and reproducible software-method demonstration only.",
            "out_of_scope": [
                "Medical diagnosis, triage, treatment planning, or patient care.",
                "Evidence of performance on real MRI/DICOM images or any clinical population.",
                "Production secure aggregation or regulatory compliance.",
            ],
            "data_limitations": (
                "All examples are synthetic 12-dimensional features, not MRI images, radiomics from patients, "
                "or data from hospitals. Synthetic class names do not make the data medically meaningful."
            ),
            "evaluation": (
                "Three synthetic client sites train the models; a fourth independently generated synthetic site "
                "is held out. Patient-group overlap is checked. Reported metrics do not establish clinical validity."
            ),
        },
    }
