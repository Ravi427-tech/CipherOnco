# A Prototype Oncology Workflow with Federated-Learning Demonstrations: Architecture and Synthetic Benchmark

**Authors:** [Insert author names and affiliations]  
**Corresponding author:** [Insert name and institutional email]  
**Manuscript type:** Software/methods paper  
**Version:** Initial manuscript draft, 13 October 2026

> **Submission note:** This draft describes the implementation in this repository and one run of its deterministic synthetic benchmark. It is not a clinical validation study. Replace the author placeholders, check every citation against the publisher's metadata, and have all authors review and take responsibility for the final manuscript. Do not present the synthetic results as evidence of diagnostic performance.

## Abstract

**Background:** Oncology software prototypes increasingly combine image review, clinical workflow support, and distributed-learning demonstrations. A system description needs to distinguish implemented functionality from clinical evidence and from privacy properties that have not been established.

**Objective:** This paper describes CareAI, a research and educational oncology workflow prototype, and evaluates the behavior of its synthetic federated-learning benchmark without making claims about real magnetic resonance imaging (MRI) or patient outcomes.

**Methods:** The application combines a React client and FastAPI service with a demonstration database, DICOM viewing and image-classification workflows, and a doctor-facing federated-learning workspace. Its site-client protocol accepts bounded model vectors and uses Paillier encryption to aggregate sample-weighted updates. A separate in-process benchmark compares local-only, federated averaging (FedAvg), FedProx, and a centralized reference on generated 12-feature, four-class data. Three synthetic training sites and one held-out synthetic site are generated in each of three repeats. Each site contains 120 generated subjects with two rows per subject. The benchmark uses 12 federated rounds and three local epochs per round; no patient records or external datasets are used.

**Results:** In this run, held-out accuracy and macro-F1 (mean ± population standard deviation across three synthetic repeats) were 0.7486 ± 0.1663 and 0.7392 ± 0.1690 for FedAvg; 0.7458 ± 0.1671 and 0.7355 ± 0.1704 for FedProx; 0.7528 ± 0.1619 and 0.7435 ± 0.1637 for the centralized reference; and 0.6593 ± 0.1527 and 0.5968 ± 0.1736 for local-only training. The generated held-out site is not representative of a clinical population. The observed variation and small number of repeats do not support inferential or clinical conclusions.

**Conclusion:** CareAI demonstrates an application workflow and bounded federated-learning mechanisms that can be exercised with synthetic data. The benchmark is useful for checking reproducibility and software behavior, but it does not establish MRI classifier validity, clinical utility, or production-grade privacy. Evaluation with governed, multi-site clinical data and independent security review remain prerequisites for any clinical interpretation.

**Keywords:** oncology informatics; federated learning; synthetic data; Paillier encryption; software prototype; reproducibility

## 1. Introduction

Medical institutions may be unable or unwilling to pool sensitive records for model development. Federated learning offers a way to train across separate data holders by coordinating model updates rather than collecting raw examples centrally [2]. Encryption can further reduce what a coordinator learns from individual updates, although the protection depends on the protocol, key management, threat model, and operational deployment.

Recent work has described federated and explainable-AI approaches to brain-tumor classification using multi-institutional MRI data [1]. The present work has a different and narrower purpose: it documents a working oncology workflow prototype and evaluates a synthetic benchmark included in its codebase. It does not reproduce the reference study, reuse its reported clinical results, or claim equivalent data, explainability, or validation. In particular, the benchmark described here operates on generated numerical features rather than MRI pixels.

CareAI is a local research and educational demonstration, not a clinical information system or medical device. The wider application includes demonstration patient and appointment workflows, DICOM viewing, a pinned pretrained brain-MRI image classifier, and prototype report exports. These modules are not evaluated in the benchmark reported here. The federated-learning component is likewise a bounded prototype: its normal site-client protocol and its synthetic methods benchmark are separate execution paths with different security properties.

This paper makes three limited contributions:

1. It documents how the prototype connects oncology workflow screens with a site-client federated-learning demonstration.
2. It specifies the synthetic benchmark design and reports the metrics produced by a reproducible three-repeat run.
3. It records implementation and evaluation limitations that must be resolved before using real clinical data or making clinical claims.

### 1.1 Motivation and scope

The motivation for this prototype is primarily integrative. A federated-learning library in isolation does not demonstrate how a site administrator enrolls an organization, how a site operator obtains a task contract, or how a clinician's confirmed label can be kept local to that site. Conversely, a workflow application can include an “AI” interface without showing whether its models are separately trained, connected to the interface, or validated. A useful technical description therefore needs to expose the boundaries between user-facing workflow, site-local computation, coordinator services, and evaluation.

CareAI is intentionally described as a prototype rather than a clinical product. The project contains application features that are commonly grouped under clinical decision support, but the existence of a screen or API is not evidence of clinical performance. The benchmark asks a narrow software-methods question: when the implemented linear algorithms are given the generated data specified below, what summary scores does the code produce on its generated held-out site? It does not ask whether brain tumors can be reliably classified in clinical practice.

The project also separates three operations that might otherwise be conflated. First, the scan-analysis screen invokes an externally pretrained model that is pinned to a particular model revision. Second, the site-side MRI training adapter uses hand-crafted image statistics and a compact linear classifier. Third, the benchmark synthesizes 12-component vectors directly and compares optimization procedures. Neither the federated site adapter nor the benchmark fine-tunes the pretrained image model. This separation is central to interpreting the work: only generated vectors are used in the quantitative comparison, and no classifier in that comparison has been evaluated on patient MRI.

The paper uses “site” to mean a software participant or generated client, not a hospital that has contributed clinical data. The generated sites are mathematical partitions. They do not model institutional governance, patient referral patterns, scanner vendors, imaging protocols, or the prevalence of disease. Similarly, “held-out site” describes a code-level partition, not an external clinical validation cohort. These terms are retained to document the benchmark's organization while avoiding an implication of real-world generalization.

### 1.2 Research questions

The manuscript addresses four descriptive questions:

1. Which application components are implemented, and how are their responsibilities separated?
2. How does the site-client protocol represent updates and form a sample-weighted aggregate?
3. How does the benchmark construct its synthetic training and held-out data, and how are the four baseline procedures configured?
4. What numerical metrics result from the benchmark's documented default configuration, and what conclusions are and are not warranted by those metrics?

No confirmatory hypothesis test is pre-specified. The small, deterministic benchmark is intended to be inspectable and rerunnable rather than to provide statistical evidence for a clinical claim.

## 2. Background and related work

### 2.1 Federated optimization

In a federated setting, participants keep local examples in their own environment and send model updates to a coordinating service. FedAvg is a widely used baseline: clients perform local optimization and the server averages the resulting model parameters, typically weighting each client's contribution by its number of examples [2]. This reduces raw-data transfer but does not by itself prevent information leakage from updates. The amount of local work between rounds, differences in local label distributions, participant drop-out, model size, and network reliability can all affect the behavior of an actual deployment.

FedProx extends the local objective with a proximal term that discourages a local model from moving too far from the current global parameters [4]. It is designed to address aspects of client heterogeneity in federated optimization. The implementation in this repository uses a fixed coefficient, μ = 0.05, for a deliberately small linear model. This setting is an implementation choice, not a tuned clinical optimum. The benchmark offers only a narrow comparison of the two procedures under its generated distribution and optimization budget.

Federated learning should also be distinguished from decentralized data storage, encryption, and governance. Training without transferring raw examples can reduce one category of data movement, but model updates can still reveal information. Privacy protections require an explicit threat model, appropriate cryptographic and statistical mechanisms, secure deployment, and governance controls [5–7]. This manuscript therefore avoids treating the word “federated” as a synonym for “private.”

### 2.2 Privacy-enhancing techniques and medical imaging

Paillier encryption is an additive homomorphic public-key cryptosystem: ciphertexts can be combined so that decrypting the result yields a sum of plaintext values [3]. In an aggregation protocol, encrypted weighted parameters and an encrypted weight count can be summed before decryption, allowing a coordinator to recover a weighted aggregate without directly reading each plaintext contribution—provided the private key is unavailable to that coordinator and protocol assumptions hold. That proviso matters here: the prototype's coordinator process creates and retains the private key. Its current architecture therefore demonstrates the arithmetic path, not an adversarially robust secure aggregation guarantee.

Secure aggregation schemes have been studied for federated learning, including protocols designed for settings where a server should recover sums but not individual client updates [5]. Medical-imaging research has likewise discussed federated learning and privacy-preserving computation as potential ways to support collaboration across institutions [6,7]. Such work is motivation and context, not evidence that the present prototype meets their security assumptions. It does not implement threshold decryption or the secure-aggregation protocol in [5].

### 2.3 Reporting standards and the need for bounded claims

Medical-imaging AI reporting guidance emphasizes transparent description of data, model development, evaluation, and limitations [8]. The present report follows that principle by naming the benchmark data as synthetic, describing the split and optimizer, and reporting implementation constraints. Reporting detail cannot substitute for representative data or independent evaluation; it makes the software experiment easier to interpret and reproduce.

The user-provided reference paper concerns a federated and explainable-AI framework for brain tumor diagnosis using multi-institutional MRI data [1]. It is used here as a topical and structural reference only. The present repository does not include that paper's dataset or model, does not implement its reported experiment, and does not reproduce its accuracy or explainability findings. The projects differ in data, task implementation, evaluation, and claims. Similarity of a broad topic does not establish methodological equivalence.

## 3. System description

### 3.1 Application scope

The application uses a React frontend and FastAPI backend. It supports a local SQLite demonstration database and can be configured to use PostgreSQL. Its doctor workspace includes demonstration-record management, symptom review, appointments, scan browsing, treatment-plan drafts authored and reviewed by clinicians, and research-oriented reports. The patient-facing functions are also demonstration workflows. The repository explicitly warns against using the prototype for real clinical decisions or real patient data.

The image-classification screen uses a separately pinned pretrained SigLIP 2 model for a four-label brain-MRI research demonstration. It processes a selected image or slice; it does not provide full-volume interpretation, segmentation, staging, or treatment recommendations. The federated linear model described below does not fine-tune or replace that pretrained classifier, and federated model versions are not consumed by the scan-prediction screen.

### 3.2 Application architecture and data boundaries

At a high level, the system has a browser-based React application, a FastAPI backend, and a relational data store. The backend can use SQLite for local demonstration or PostgreSQL when configured. Its API is divided into feature-specific route modules, including authentication, scans, reports, clinical trials, symptoms, treatments, and federated learning. A vector-store and retrieval service can support operator-verified local knowledge lookup; no guideline corpus is bundled or automatically seeded. Optional external services are configuration-dependent and are not required to execute the synthetic benchmark.

The workflow UI distinguishes patient and doctor roles. Doctors can browse demonstration patient records, appointments, scan data, and draft care plans, and can access the federated research workspace. Patient-facing functions include appointment information and symptom entry. The repository describes these as prototypes, not as a validated EHR or clinical communications service. Generated or exported content requires human verification and is not a medical recommendation.

The system uses multiple boundaries that should not be confused with a full privacy architecture. Role-based routes, signed sessions, and local database ownership checks are application access controls. Site tokens authenticate a site-client request to the federated endpoints. HTTPS is required by the site SDK. These measures help control access and transport, but do not prove that a deployment meets a healthcare regulation or that data are safe from all authorized operators, compromised hosts, metadata leakage, or model-inversion attacks.

The scan workflow accepts supported images and DICOM data for browsing and selected-slice analysis. The image service applies DICOM modality and VOI transformations when available and handles photometric inversion during preprocessing; the workflow operates on a selected slice, not an automatically interpreted volume. A scan label used for site-local training must be explicitly confirmed by a doctor. The prediction itself is not automatically promoted to a training target. Confirmation is stored with the local scan record and audit event, and only confirmed records are loaded by the site-local adapter.

The federated coordinator stores site metadata, round state, encrypted update payloads, and model-version metadata. It does not receive raw scan files from the site-client update endpoint. Nevertheless, the larger application has its own scan storage and other record paths, and this manuscript makes no claim that all data in every deployment remain confined to an institution. The local database is part of each prototype installation; whether it is truly site-controlled depends on the installation, operator, backup procedures, and network configuration.

### 3.3 User workflow and interaction boundaries

The workflow begins with a doctor or site administrator provisioning a participating site. The provisioning response contains a site identifier and a random token, which is displayed once. The database retains a SHA-256 digest rather than the token itself. The operator is expected to transfer the token using a site-approved secret-management channel. Revocation and token rotation are supported. These controls address credential lifecycle within the prototype but do not replace institutional identity management, secure enrollment, or operational monitoring.

A doctor can initiate a task-specific round after the minimum number of active sites has been met. The server creates an initial parameter vector (or uses the latest version for the task), records a collecting round, and generates a Paillier key pair. The site's client then retrieves the round contract through an authenticated HTTPS request. A local adapter receives the task and initial parameters, reads local records, performs its training, and returns a parameter vector plus the local sample count. The client encrypts the weighted vector and count, then submits them to the coordinator. An incomplete round remains collecting; successful completion requires the configured minimum number of distinct site submissions.

The site-client SDK disables redirects for requests to the coordinator and validates the response status. It checks that the local model vector has the expected length, and it uses bounded parameter and sample-count inputs before constructing ciphertext payloads. The API rejects unauthenticated sites, duplicate updates, mismatched parameter dimensions, and updates for rounds that no longer accept submissions. These are software-level checks. They do not validate whether an update was produced by honest training, whether a site's declared sample count is truthful, or whether a submitted parameter vector is statistically reasonable beyond the enforced bounds.

The built-in synthetic training demonstration is deliberately separate from the regular site workflow. It creates temporary synthetic site identities, performs three encrypted aggregation rounds, evaluates on generated held-out features, and removes temporary demo identities and encrypted update rows after completion while retaining aggregate round/model metadata. The user-facing benchmark is separate again: it creates generated cohorts in memory and compares methods without contacting the encrypted round endpoints. This distinction is summarized in Table 1.

**Table 1. Three distinct machine-learning paths in the prototype.**

| Path | Input | Aggregation/training | Evidence in this paper |
|---|---|---|---|
| Pretrained scan inference | Selected image or MRI slice | Pinned pretrained SigLIP 2; no federated update | Not evaluated |
| Encrypted demonstration round / site-client adapter | Synthetic features in demo, or locally stored confirmed scan previews in site adapter | Compact softmax model; Paillier encrypted sample-weighted updates in protocol | Protocol described; no real-scan performance |
| Benchmark | Generated 12-feature vectors | In-process local-only, FedAvg, FedProx, centralized reference | Metrics reported in Section 6 |

The benchmark is not a simulation of the complete application user journey. It does not measure clinician usability, clinical time saved, data-entry burden, patient experience, diagnostic workflow safety, or endpoint latency. It has no user interaction once invoked and does not call the image-processing service.

### 3.4 System diagram

Figures 1-3 show three separate views of the application: its overall component architecture, the site-client update path, and the synthetic benchmark results. Figure 1 is a high-level software diagram, not a claim that model training, inference, and patient-record access are integrated into one validated clinical model. Figure 2 distinguishes the local training client from the coordinator and highlights the current key-custody limitation. Figure 3 visualizes the same synthetic metrics reported numerically in Tables 2 and 3; it is not an independent experiment.

**Figure 1.** High-level CareAI architecture and workflows. The diagram shows application-level components; it does not depict a clinical deployment topology or a production-grade security boundary.

![CareAI system architecture](./system-architecture-overview.png)

**Figure 2.** Federated site-client workflow. Raw examples are used by the site-local adapter, while the client sends encrypted weighted parameters and counts; the coordinator's in-process private key means that individual updates are not confidential from that backend process. The benchmark path is separate and unencrypted.

![Federated site-client update workflow](./federated-round-workflow.svg)

**Figure 3.** Accuracy and macro-F1 on the generated held-out site. Bars show the three-repeat means and whiskers the population standard deviations. All data are synthetic numerical features; these results are not clinical MRI performance.

![Synthetic benchmark mean metrics and population standard deviations](./synthetic-benchmark-results.svg)

### 3.5 Federated site-client protocol

The doctor-facing workspace supports site enrollment and task-specific rounds. A site's token is displayed at provisioning and the database stores its SHA-256 digest. An enrolled site authenticates to the coordinator and runs a local adapter through the repository's site-client SDK. The adapter receives a task identifier and initial parameter vector, performs site-local training, and returns updated parameters and a local example count. The client encrypts the sample-weighted parameters and count before submission. The coordinator combines encrypted values and produces a versioned aggregate.

This protocol is deliberately bounded: parameter vectors are limited to at most 256 scalar values, and a round requires at least two sites. The site-client endpoint is intended to be accessed over HTTPS. It does not transfer raw examples through the federated update endpoint, but this alone is not a complete privacy guarantee. The implementation creates the Paillier key pair in the same backend process that coordinates a round and retains the private key in process memory. Consequently, the backend operator can decrypt individual updates. The prototype also lacks threshold key custody, differential privacy, range proofs, and other defenses needed against malicious or curious participants. It must not be described as production secure aggregation.

For a separate brain-MRI site-local training path, the repository provides an adapter that reads doctor-confirmed scan previews from the local database and derives 12 image-statistic features for a small softmax classifier. A minimum local example count is enforced. This path is distinct from the generated benchmark and from the pretrained SigLIP inference model; no reported benchmark metric evaluates this adapter on clinical scans.

### 3.6 Synthetic training demonstration and benchmark

The application also contains a short synthetic training demonstration that exercises encrypted updates over three rounds with two generated clients. Separately, the reproducible benchmark compares four training procedures in memory. The benchmark does not call the site-client encryption endpoints and does not encrypt its in-memory updates. Its results must not be conflated with the encrypted protocol demonstration.

### 3.7 Intended use, users, and out-of-scope uses

The intended use of the project as currently implemented is education, local software exploration, and methods development with synthetic data. A developer can inspect the application's API, run its tests, exercise encrypted update handling, and rerun the synthetic benchmark. A site operator can explore the client contract with test credentials and synthetic examples. A clinician should not use the interface to diagnose, triage, select treatment, or communicate individualized care based on the outputs.

The benchmark's four label names are a convenience chosen to mirror the class labels of the separate pretrained research classifier. They are not evidence that simulated features correspond to tumor morphology, histology, or clinically meaningful MRI patterns. Even qualitative observations such as one synthetic class being easier to classify cannot be extrapolated to patient images. The name “brain MRI benchmark” refers to the application task identifier and conceptual label set, not to an imaging dataset.

The system does not automatically prescribe treatment or use generated radiotherapy values as patient-specific recommendations. Treatment-plan functions are clinician-authored drafts with status actions and completeness checks. Reports and FHIR-formatted exports are preliminary software outputs requiring external validation. In this manuscript, these wider application modules are described only to situate the federated-learning work; they are not tested or scored.

## 4. Federated protocol and privacy analysis

### 4.1 Sample-weighted aggregation

Let site \(k\) hold a local parameter vector \(w_k \in \mathbb{R}^{d}\) and report an example count \(n_k\). For a set of \(K\) accepted sites, the sample-weighted global vector is

\[
w_{\mathrm{global}} = \frac{\sum_{k=1}^{K} n_k w_k}{\sum_{k=1}^{K} n_k}.
\]

The site client forms \(n_k w_k\) locally. Paillier's additive homomorphism permits the coordinator to combine ciphertexts corresponding to each coordinate and to combine encrypted counts. Under the implemented workflow, the coordinator decrypts the coordinate-wise weighted sums and the total count, then divides each sum by that count to obtain the aggregate. The protocol is intended to conceal plaintext per-site vectors from a coordinator that cannot access the private key; however, this implementation does not meet that assumption because key generation and decryption occur in the coordinator process.

The routine model-vector workflow is capped at 256 parameters and requires at least two sites. The brain-MRI research vector contains 52 values: a \(13 \times 4\) matrix, corresponding to 12 features plus an intercept for four output classes. An update includes encrypted parameters weighted by the site's declared sample count and an encrypted count. Updates are retained as ciphertext representations in the database. A round records task identity, minimum site count, parameter count, status, initial vector, and public key modulus; a completed aggregate creates a model-version record.

### 4.2 Protocol state and validation

The round lifecycle has three broad states: creation, collection, and completion (or failure). At creation, the task identifier, parameter count, minimum site count, and initial vector are validated. A normal round cannot be created unless enough active non-demo sites exist. A site authenticates using its provisioned identifier and token, reads the round configuration, trains locally, and posts one update. A site cannot submit twice to the same round. Once the minimum number of updates has been received, the coordinator forms an aggregate and creates a version record. A coordinator restart makes a collecting round unresumable because the private key is only in memory; the round is marked failed rather than silently treated as completed.

The client applies HTTPS-only URL validation before network requests. It requests a task contract, invokes the supplied adapter, encrypts the resulting local parameters and count, and submits the ciphertexts. The SDK uses finite numeric values and bounded counts/parameters. The server checks the public-key representation and vector shape and imposes aggregate bounds. Such checks reduce accidental malformed requests and constrain some extreme numeric inputs. They do not cryptographically prove that a client used the declared data or training code.

### 4.3 Threat model and known limitations

The prototype's implicit trust model is a demonstration in which enrolled clients and the backend process are operated by trusted users. It does not resist a malicious coordinator, a compromised backend, colluding clients, maliciously crafted model updates, or inference attacks by an authorized party. The private key's co-location with the coordinator is a direct architectural limitation: a backend administrator or process compromise can decrypt individual updates while a round is active. A restart loses the private key and interrupts collecting rounds.

The implementation does not provide differential privacy. No formal privacy budget or noise calibration is applied to updates or aggregates. It does not provide threshold key custody or secure multiparty computation. It does not require zero-knowledge range proofs to demonstrate that ciphertext plaintexts obey a site-side bound. Server-side validation sees ciphertexts and can validate structure, but cannot establish that an encrypted update corresponds to actual training. The model's parameters and outputs can still leak information under some threat models even when raw examples are not transmitted.

The minimum participant count is not a complete small-cohort privacy control. Aggregates with few participants can be more revealing, and a minimum number of organizations does not prevent a participant from manipulating its update or using repeated queries for differencing. The application limits task vectors and updates, but it has no documented formal privacy analysis, adversarial simulation, or external cryptographic audit. The terms “encrypted update” and “sample-weighted aggregation” describe implemented mechanics; they should not be interpreted as a certificate of privacy.

For a real collaboration, the system would require a documented adversary model and protocol review, separation of key custody from the coordinator, preferably threshold-based decryption, privacy accounting where appropriate, authenticated and governed membership, replay and abuse controls, update validation, audit procedures, key rotation, incident response, and deployment hardening. Any change to the protocol would itself need testing and an updated security analysis. These future controls are requirements, not capabilities claimed by this work.

## 5. Benchmark methods

### 5.1 Generated data and partitioning

The benchmark generates four-class data for labels named “No Tumor,” “Glioma,” “Meningioma,” and “Pituitary.” These are label names in a software simulation; they do not denote patient diagnoses. Each example is a 12-dimensional numerical feature vector generated around a synthetic class center with added noise and site-specific feature shift. Each of three synthetic training sites samples a different class mixture. A fourth, independently generated synthetic site is held out for evaluation and uses a uniform class prior.

Each site has 120 generated subjects, with two feature rows per subject (240 rows per site). A subject identifier is shared by its two rows. The implementation checks that subject groups at the held-out site do not overlap the training sites and that each site contains the expected number of unique generated subjects. The dataset is regenerated for each repeat using a specified seed. There are no downloaded datasets, MRI images, or patient records in this benchmark.

### 5.2 Synthetic data-generation process

The generator is deterministic for a given integer seed. It samples a four-class center matrix and a site-offset matrix from normal distributions. For each training site, a four-element class-probability vector is drawn from a symmetric Dirichlet distribution with concentration parameter 0.45, producing intentionally variable class mixtures. The held-out site's class probabilities are fixed at one quarter per class. Subject labels are then sampled from the corresponding site distribution.

For subject \(i\) at site \(s\) with class \(c_i\), the subject-specific feature mean is the class center plus the site offset. Two rows are generated for each subject by adding independent feature noise. In code, each feature coordinate's Gaussian noise has standard deviation 0.85; site offsets are sampled with standard deviation 0.35, and the class-center scale is 0.7. These settings induce label and feature heterogeneity by construction. They are arbitrary simulation parameters chosen for a software benchmark and are not estimated from MRI, clinical cohorts, scanner studies, or epidemiologic data.

The benchmark uses three sites for training and one fully held-out site for evaluation. Each of the four sites contributes 120 generated subjects and 240 rows. Group identifiers are generated by site and subject, and a runtime check rejects any overlap between training and held-out subject sets. Each repeat also checks the expected unique-subject count within every site. These checks establish that the code has not mixed its synthetic subject groups across the specified split; they do not address data leakage risks in any future clinical dataset.

The implementation generates all sites from one generator invocation per repeat and returns the first three as clients and the fourth as holdout. The code also computes hashes over each site's name, feature array, labels, and group identifiers. The resulting digest is useful for determining whether a subsequent run generated identical arrays with the same implementation/runtime conditions; a hash does not provide data provenance beyond that code path.

### 5.3 Model and objective

For a feature vector \(x_i \in \mathbb{R}^{12}\), the classifier appends a constant intercept to create \(\tilde{x}_i \in \mathbb{R}^{13}\). It computes four logits using a parameter matrix \(W \in \mathbb{R}^{13 \times 4}\), applies softmax, and predicts the index with the largest class probability. Flattening \(W\) gives \(13 \times 4=52\) scalar parameters. The class names map to integer indices in a fixed order: No Tumor, Glioma, Meningioma, and Pituitary.

The local training function calculates the full-batch gradient of multiclass cross-entropy plus L2 regularization on the feature weights; the intercept is excluded from the explicit L2 term. A fixed gradient-descent step updates the parameter matrix. In FedProx mode, the gradient also includes a penalty pulling the current local parameters toward the round's reference parameters. The experiment uses one fixed learning rate, number of epochs, and regularization setting for every repeat and method. These values are documented for reproducibility, not selected via an independent model-selection procedure.

The benchmark comparisons use the same initialization within each repeat for local-only, FedAvg, FedProx, and the centralized reference. The data seed is `DATA_SEED + repeat_index`; the initialization seed is `DATA_SEED + 10000 + repeat_index`, with the repeat index beginning at zero in code. The local-only method trains each client from the common initial matrix for 36 epochs and does not aggregate its independently learned models. Its per-repeat metrics are averaged across the three client models evaluated on the same held-out site. This is intentionally a local-only reference, not an ensemble deployment.

FedAvg starts from the repeat's initial matrix. At every one of 12 rounds, the three sites locally optimize from current global parameters for three epochs. The server computes the row-count weighted mean of the site models. FedProx repeats the same structure with μ = 0.05. The centralized reference concatenates the three training clients' generated rows and performs 36 full-batch epochs from the same initial matrix. The nominal epoch budget is matched as 12 × 3 = 36, though local and centralized optimization differ in how gradients and data are applied.

### 5.4 Metrics and aggregation across repeats

For each method and repeat, the implementation computes a four-by-four confusion matrix \(C\), with the true label on rows and predicted label on columns. Accuracy is \(\mathrm{tr}(C)/\sum_{ij}C_{ij}\). Per-class precision and recall are calculated from the corresponding row and column totals, with denominators protected against zero counts. The class-specific F1 score is their harmonic mean; macro-F1 averages the four class F1 values with equal class weighting. Thus, class frequency does not directly weight macro-F1, although a class can have zero recall or precision in any particular repeat.

Across repeats, the benchmark reports an arithmetic mean and population standard deviation for accuracy and macro-F1. Population standard deviation is used (`ddof=0`); it is not a standard error and does not imply a confidence interval. Mean per-class recall and mean confusion matrices are also reported. For local-only, per-client held-out metrics are averaged within each repeat before contributing one run summary. This makes the repeat the unit for the summary statistics, not each generated row or each local client.

No statistical hypothesis tests, paired inferential comparisons, calibration measurements, confidence intervals, decision-curve analyses, or subgroup analyses are performed. The dataset generator itself changes by seed, so the observed spread combines changes in generated cohort composition, generated class and site parameters, and initialization. It should not be attributed exclusively to model initialization or interpreted as a sample from a clinical distribution.

### 5.5 Runtime, software, and reproducibility details

The reproducible benchmark function accepts the number of repeats, federated rounds, and local epochs as parameters and validates their ranges. It places an upper bound on the product of repeats, rounds, and local epochs to limit the compute budget. The reported run used the function's configuration of three repeats, twelve rounds, and three local epochs, on Python 3.14.0 and NumPy 2.4.3. The run is deterministic under the recorded generator and initialization seeds and the tested numerical runtime; exact floating-point results can in general depend on software and platform details.

The experiment produces a source-code digest, a configuration digest, dataset digests by repeat, a combined dataset digest, and per-repeat model digests. The dataset digest for the reported run is `819bc7418d931855e61d8928c0b2a946fcc5397c4614219d8f4ad63bd8600d9a`, and the configuration digest is `9584fadcf6d9edc956147620270408d803733946ac9bd403c8b5a7468d7e4cad`. The configuration includes the seeds, optimizer description, number of sites, heterogeneity description, and library versions. The benchmark endpoint stores experiment results as JSON in an experiment table; running the core function alone need not persist results.

For independent reproduction, a reader should check out the stated software version, install the declared Python dependencies, run `run_brain_mri_benchmark(repeats=3, rounds=12, local_epochs=3)`, and compare the generated digests and summary metrics. The exact repository version should be archived alongside any formal release of this paper. The present workspace did not provide a public immutable release identifier, so the authors should add the commit or archive DOI before publication. Reproducibility within this codebase does not imply independent replication.

### 5.6 Separation from image-model evaluation

The application includes a pretrained four-class image model loaded from a pinned external model repository revision. The model identifier and revision are implementation details; they do not supply evidence of performance in this application. No benchmark dataset, held-out patient cohort, or performance report for that model is included in the experiment documented here. The user interface analyzes the selected image or selected MRI slice rather than all slices in a volume.

The site-local adapter is another distinct code path. It loads locally stored scan previews with a doctor-confirmed label, extracts 12 simple intensity and spatial-statistic features from each supported raster preview, and trains a small softmax classifier locally. The feature values are not the 12-dimensional synthetic benchmark features; they have image-derived definitions. The adapter requires the configured minimum number of local examples and returns a 52-parameter vector. It has unit tests for the feature/label pipeline and local-only data access behavior, but the presence of unit tests does not constitute an imaging validation study. The adapter does not fine-tune SigLIP and does not currently replace the inference screen's pretrained model.

Any manuscript describing future imaging results would need a separate protocol specifying dataset sources, participant inclusion/exclusion, MRI sequences, preprocessing, reference standard, patient-level splits, handling of repeated slices and studies, class imbalance, model version, calibration, metrics, and independent external validation. None of those clinical details can be inferred from the synthetic vector benchmark.

## 6. Results

**Table 2. Synthetic held-out metrics across three generated repeats (mean ± population standard deviation).**

| Method | Accuracy | Macro-F1 |
|---|---:|---:|
| Local-only | 0.6593 ± 0.1527 | 0.5968 ± 0.1736 |
| FedAvg | 0.7486 ± 0.1663 | 0.7392 ± 0.1690 |
| FedProx (μ = 0.05) | 0.7458 ± 0.1671 | 0.7355 ± 0.1704 |
| Centralized reference | 0.7528 ± 0.1619 | 0.7435 ± 0.1637 |

In these generated cohorts, FedAvg and FedProx produced similar summary metrics, while the centralized reference was also similar. Local-only training had lower mean scores in this run. However, the between-repeat standard deviations are large relative to the differences among federated and centralized methods. With only three generated repeats and no real images, no statistical significance or expected clinical performance can be inferred. In particular, the numeric class labels and generated feature distributions should not be interpreted as representative of tumor prevalence, MRI acquisition, or clinical case mix.

### 6.1 Per-class recall

The mean recall across repeats varied by synthetic label and method (Table 3). The label distribution at the held-out site is uniform by construction, but each individual finite cohort can deviate from exactly equal class counts. These class-level values describe only the generated distribution and should not be interpreted as sensitivity for a tumor subtype.

**Table 3. Mean synthetic held-out recall by label across three repeats.**

| Method | No Tumor | Glioma | Meningioma | Pituitary |
|---|---:|---:|---:|---:|
| Local-only | 0.4211 | 0.7523 | 0.7339 | 0.7619 |
| FedAvg | 0.5816 | 0.9043 | 0.7567 | 0.7823 |
| FedProx | 0.5749 | 0.9043 | 0.7567 | 0.7769 |
| Centralized reference | 0.5816 | 0.8959 | 0.7612 | 0.7984 |

For this generated scenario, “No Tumor” recall is lower than the other class recalls for all four methods, while the methods achieve higher recall for synthetic Glioma. This pattern is consistent with the generated feature centers, site shifts, sampled class composition, initialization, and optimization choices in these particular repeats. Since no parameters were estimated from real imaging data, there is no basis for treating this as a clinically meaningful class-specific error pattern.

### 6.2 Synthetic site composition

Table 4 gives the training-site class counts for the first generated repeat, as recorded by the run. Each class count is a count of feature rows, not subjects; each subject contributes two rows with the same class. The marked heterogeneity illustrates why the benchmark is non-IID, but also shows how extreme a sampled composition can be in this generator. In the first repeat, for example, site A has no examples from two generated classes. This is an artifact of the chosen Dirichlet draw and finite sample size, not a statement about any hospital.

**Table 4. Generated class-row counts at the three training sites in repeat 1.**

| Synthetic site | No Tumor | Glioma | Meningioma | Pituitary | Total rows |
|---|---:|---:|---:|---:|---:|
| Site A | 0 | 0 | 62 | 178 | 240 |
| Site B | 24 | 62 | 0 | 154 | 240 |
| Site C | 18 | 16 | 14 | 192 | 240 |

Every site has 120 generated subjects and 240 rows. The held-out site also has 120 generated subjects and 240 rows. The benchmark verifies subject-group separation between these partitions. Its class counts are generated anew for each repeat, except that the held-out site's class prior is fixed to be uniform before finite sampling.

### 6.3 Reproducibility checks and output artifacts

Two independent invocations of the reported default benchmark in the current environment produced identical metrics, dataset digests, configuration digests, and model digests. This is a software-level repeatability check, not an independent implementation or third-party replication. The experiment output also includes the individual dataset seeds and model initialization seeds; these values are retained in the benchmark result structure. This manuscript reports the combined digests rather than reproducing every per-repeat hash in the main body.

The benchmark returns an explicit `synthetic_only` marker and a model-card-style limitations block. It reports its feature count, label names, generated cohort details, group split verification, method configurations, per-class recalls, and confusion matrices. The application can persist benchmark result JSON and supports CSV/JSON outputs in its research workspace. These features improve result traceability but do not address the generator's lack of biological validity.

The benchmark does not record wall-clock runtime, network throughput, ciphertext size distributions, GPU use, or energy consumption as part of the reported comparison. Those quantities are therefore not available for a systems-performance claim. The encrypted two-site demonstration exercises ciphertext creation and aggregation, but no measured communication-cost comparison with plaintext training is reported here.

## 7. Discussion

### 7.1 Interpretation of the synthetic comparison

The principal quantitative observation is that the methods had similar mean synthetic scores for FedAvg, FedProx, and the centralized reference, while the local-only summary was lower in this particular run. The largest of the observed differences should not be presented as an effect estimate for clinical generalization. The underlying data model is low-dimensional, linearly separable to varying degrees, and generated from class centers with site offsets. A small linear softmax model is well matched to that artificial representation compared with realistic high-dimensional imaging, where anatomy, acquisition, artifacts, preprocessing, and patient-level correlation matter.

The local-only method trains three site models independently but assesses all of them on the same generated held-out site. The resulting within-repeat average is useful as a simple reference but is not the only possible definition of a local baseline. A real evaluation might report each institution's external performance, pooled internal performance, and performance on a genuinely independent site separately. Here, the local score partly reflects the mismatch between each local training distribution and the fixed held-out distribution.

The modest difference between FedAvg and FedProx also has no broad interpretation. Only one proximal coefficient and one local-training budget are used. No sweep over μ, rounds, local epochs, learning rate, class-mixture severity, or number of clients is provided. As a result, the benchmark does not test the range of heterogeneity conditions where FedProx might be useful. A future methods experiment should predefine a range of synthetic scenarios and present performance over those scenarios rather than select a single configuration after observing results.

### 7.2 What the prototype demonstrates

The repository does demonstrate a connected software path for site provisioning, token lifecycle, task-specific round setup, local adapter execution, HTTPS client communication, ciphertext submission, and aggregate model version creation. Tests exercise essential cases, including site authentication, encrypted round completion, supported task/model dimensions, minimum local scan labels, and benchmark determinism. Those tests support claims about the implemented API and code paths; they do not certify the cryptographic protocol or the user-facing application.

The demonstration also makes an important data-flow distinction visible. The local image adapter explicitly queries only doctor-confirmed local scans and converts images into compact feature vectors before training. It does not include raw images or labels in the coordinator request. Nevertheless, parameter updates can leak information, and the coordinator's private key access defeats confidentiality from the process operator. The intended local-data boundary is therefore narrower than a claim of comprehensive privacy.

The wider application illustrates how scan browsing, clinical workflow records, and research tools might coexist in a prototype, but the paper does not evaluate the correctness or safety of the wider clinical workflows. A FHIR payload being syntactically generated does not establish interoperability with a receiving system. A symptom severity flag does not constitute triage. A classifier label does not diagnose a patient. These distinctions should remain visible in descriptions, screenshots, demonstrations, and any deployment materials.

### 7.3 Comparison with prior work

Prior federated medical-imaging studies commonly use real imaging collections or multi-institutional cohorts and evaluate image models under an explicitly described data protocol [1,6,7]. This work does not provide such a comparison because no compatible data or task implementation exists in the repository. Instead, its contribution is implementation documentation and a generated-vector baseline comparison. This narrower goal is compatible with prior work but should not be presented as a replication or extension of its reported accuracy.

The related literature on secure aggregation likewise addresses stronger privacy models than the one implemented here [5]. Paillier arithmetic enables aggregation over encrypted values, but a secure cryptographic primitive does not automatically make an application secure. Security depends on private-key placement, participant validation, authorization, ciphertext validation, leakage from outputs, metadata exposure, and operational protections. The present key-custody design makes it especially important not to compare its claims with systems where the server never possesses a decryptable per-client view.

### 7.4 Limitations

The limitations are substantive rather than incidental:

1. **No clinical data:** all benchmark results are from generated vectors. There is no patient cohort, MRI image collection, histopathology reference, or external hospital evaluation.
2. **Highly simplified data model:** features are generated from Gaussian class centers, site shifts, and Gaussian noise. This generator cannot represent MRI acquisition physics, anatomy, lesions, scanner variation, segmentation boundaries, clinical confounding, or label uncertainty.
3. **Only three repeats:** population standard deviations from three repeats are unstable descriptive summaries. The study does not support confidence intervals or inferential comparisons.
4. **Limited model class:** the benchmark is a 52-parameter softmax regression model. It does not test modern deep-learning architectures or the pretrained scan model.
5. **Incomplete scenario coverage:** the benchmark uses three clients, one held-out client, one local epoch count, one learning rate, one FedProx coefficient, and a fixed set of generated shifts. No ablation or robustness sweep is performed.
6. **Non-equivalent optimization paths:** although the nominal number of local epochs is matched, centralized full-batch optimization and local client optimization use data in different gradient steps. Results reflect those exact implemented procedures.
7. **No protocol timing or resource analysis:** the work does not measure real network latency, encrypted payload size, bandwidth, compute costs, GPU use, or client availability.
8. **Coordinator key access:** the coordinator process holds the private key for the active round and can decrypt site updates. The key is ephemeral and a restart interrupts collecting rounds.
9. **No formal privacy mechanism:** no differential privacy, threshold decryption, range proofs, formal leakage analysis, or independent security audit is provided.
10. **No clinical or human-factors assessment:** no clinician usability study, prospective workflow study, patient study, or evaluation of effects on decisions is reported.
11. **No explainability validation:** although the wider application contains attribution-related code paths, the experiments in this paper do not evaluate interpretability, faithfulness, stability, or clinician usefulness.
12. **Prototype status:** authentication, storage, exports, and integrations are configuration-dependent; the project itself warns that it is not a hospital-grade EHR or medical device.

### 7.5 Ethical and governance considerations

Use of medical data in a future multi-site study would require governance at every contributing site, including appropriate ethics review, legal basis, consent or waiver where applicable, data minimization, defined purposes, retention rules, access policies, and processes for withdrawal or incident response. A federated architecture does not remove the need for these decisions. The present benchmark requires none of these data approvals because it generates synthetic arrays, but future use of the local scan adapter with real records would require institutional authorization and a reviewed protocol.

Label quality is a further concern. The adapter relies on a doctor-confirmed class, but confirmation in a user interface does not guarantee a consistent reference standard across sites. A clinical study would need explicit label definitions, adjudication, handling of uncertain cases, and measurement of inter-reader agreement when relevant. Site-level variation could reflect different populations, acquisition protocols, or annotation practices; an algorithm should not be used to erase or conceal such differences.

The patient-facing and clinician-facing application surfaces also need human-centered evaluation. Interfaces may encourage automation bias if predictions are presented as authoritative. In a research setting, uncertainty, model limitations, and the non-diagnostic status of outputs should be prominent. In any potential clinical setting, integration, monitoring, access controls, audit trails, usability, and human override must be assessed as part of the system rather than inferred from model metrics.

## 8. Future work

### 8.1 Benchmark improvements

The first stage of methodological work should improve the benchmark's value as a controlled testbed without pretending it is a clinical cohort. Useful extensions include a broader grid of site-heterogeneity strengths, number of sites, class imbalance, local epoch counts, communication rounds, and initialization seeds. The evaluation could report each repeat's raw metric, paired differences, confusion matrices, and computational costs. Such changes should be planned before examining the outcomes and should retain deterministic seeds and complete configuration records.

Synthetic scenarios could include explicit missing classes, label noise, feature noise, changes in local sample sizes, or client drop-out. These should be treated as controlled stress tests of the algorithms, with a clearly stated generator and known limitations. They can identify coding issues such as aggregation mistakes or instability under extreme values, but they remain synthetic. The generated features should not be calibrated to suggest MRI realism unless supported by a separate validated data-generation study.

The benchmark could additionally measure the actual encrypted site-client path with generated data, including client-side computation time, bytes transferred, server aggregation time, and failure recovery. This would require reporting the public-key size, parameter count, serialization assumptions, number of clients, network environment, and timing methodology. It would still be an engineering benchmark rather than a clinical-performance study.

### 8.2 Security engineering

A security-focused revision should move private-key operations outside the general application process, ideally to a reviewed threshold-decryption or secure-aggregation design appropriate to the intended adversary. The design should document what each role sees, what happens when participants drop out, how malicious inputs are constrained, what metadata are logged, and how repeated aggregate queries are controlled. A formal threat model should address server collusion, site collusion, compromised credentials, replay, malicious clients, and inference from the resulting model.

The application should be assessed by qualified independent reviewers before any connection to real sites. Such a review should include source analysis, dependency and deployment configuration, network exposure, key and secret management, database access, logging, authentication and authorization, backup and recovery, and incident handling. Independent review would not itself establish clinical safety; it is a necessary but separate evaluation.

### 8.3 Clinical evaluation prerequisites

A later clinical study should begin with a precise intended-use statement and a clinically justified endpoint, then define eligible participants, sites, imaging protocols, reference labels, and missing-data rules. Patient-level partitions must prevent leakage among images, slices, and repeated studies. A multi-site design should distinguish development, internal validation, and external test sites. Protocols should be prespecified, and analysis should report class-specific measures, uncertainty, calibration, subgroup performance, failure cases, and decision impact where appropriate.

The intended clinical model must also be specified. If the target is the pretrained image classifier, the evaluation should not use metrics from the synthetic softmax benchmark. If the target is the federated feature-based adapter, that adapter needs a separate evaluation on appropriate images and labels, followed by a comparison against local and centralized training under the same cohort and protocol. Model updates should be versioned and traceable, and a global model should not be deployed to inference screens without a validated integration and human approval process.

## 9. Conclusion

CareAI is a research and educational oncology workflow prototype that includes a bounded federated-learning protocol and a separate synthetic benchmark. On the generated benchmark, FedAvg and FedProx produced held-out metrics close to a centralized reference, with substantial variation across the three generated repeats. These values characterize only the software's synthetic test setting. They do not provide clinical evidence, validate an MRI classifier, or establish production privacy. The next meaningful step is a prespecified, governed, independently reviewed evaluation—not extrapolation from synthetic scores.

The technical value of the current work lies in making its boundaries explicit: the image-inference model is separate from the compact federated model; the benchmark is separate from encrypted aggregation; and the prototype's encrypted update flow is separate from a complete privacy guarantee. Keeping those distinctions intact is essential for interpreting the measurements and for deciding what evidence should be generated next.

## Appendix A. Federated round lifecycle and data inventory

This appendix restates the implemented round lifecycle as a data-flow inventory to make clear what a participating process handles. It is not a deployment checklist and does not imply that all risks have been mitigated.

**Table A1. Federated-round stages, inputs, outputs, and principal caveats.**

| Stage | Site/client input | Coordinator action | Persisted or returned information | Caveat |
|---|---|---|---|---|
| Site enrollment | Site display name | Generates site identifier and random token; hashes token | Site ID, name, token digest, status, timestamps; token shown once | Enrollment is not independent site identity verification |
| Round creation | Task ID, vector length, minimum site count | Checks configuration and active-site count; creates Paillier key pair | Round metadata, initial vector, public modulus; private key in process memory | Coordinator process can decrypt updates |
| Configuration retrieval | Site ID and token | Authenticates site and returns task contract | Initial vector, public-key modulus, bounds, round metadata | HTTPS is required by SDK; deployment trust is external |
| Local training | Task contract and site-owned examples | No direct access to local examples | Local adapter returns model vector and example count | Client honesty and labels are not cryptographically verified |
| Update submission | Encrypted weighted vector and encrypted count | Checks round, participant, dimensions, bounds and duplicates | Ciphertext JSON, participating-site count, last-seen metadata | Ciphertext storage does not prevent key-holder decryption |
| Aggregation | Accepted ciphertexts | Adds encrypted coordinates and counts; decrypts totals; divides by count | Aggregate parameters, model version, round status | No threshold key custody, DP, or range proofs |
| Restart during collection | No new client input | Detects missing in-memory round key | Round is marked failed; operator must create another round | Round cannot resume after restart |

The site identifier and token serve different roles. The identifier selects the enrolled site record; the token authenticates the caller. The stored digest allows comparison without retaining the original token. A deployment should still deliver the token out of band, limit its exposure in logs and process environments, rotate it after suspected compromise, and revoke sites when participation ends. These are operational recommendations; they are not measured properties of the software.

The round configuration supplies a bounded task contract rather than a general model schema. The task identifier determines the expected local training implementation. For the working four-class feature model, a parameter vector has 52 real-valued coordinates. The client refuses a non-HTTPS coordinator URL, invokes the local adapter only after receiving the round configuration, encrypts sample-weighted parameters and an example count, and posts the result. A deployment should pin the adapter and client software version at every site and record that version with experimental provenance; the current benchmark's code hash does not provide such site-client provenance for real participation.

### A.1 Operational state and recovery implications

A collecting round is a stateful protocol instance. The database stores its round record and received ciphertexts, while the public and private Paillier key objects are retained in process memory. Persistence of the round row therefore does not imply persistence of all cryptographic state. If the backend process stops, the private key is unavailable after restart, so the application cannot complete the previous collecting round. This implementation fails interrupted rounds rather than silently reconstructing a key or treating missing updates as valid.

For an engineering evaluation, the round state transitions should be tested under a range of operational events: client timeout before training, timeout during submission, duplicate submission, site revocation during collection, coordinator restart, invalid ciphertext serialization, minimum-site threshold not reached, and transaction rollback during model-version creation. Unit tests cover selected authentication, validation, encryption, and completion paths, but this manuscript does not report exhaustive fault-injection testing. Production deployment would require durable key-state design, transactionally consistent recovery, monitored failure handling, and an explicit policy for partial participation.

### A.2 Data visibility by role

The site operator is responsible for local data access and local training. In the site-local image adapter, the operator's installation reads preview bytes and doctor-confirmed labels from its local database. The site process has access to these values because it performs feature extraction and optimization. The coordinator receives the encrypted update payload and protocol metadata, including the site identifier, task, round, and participation timing. The database stores ciphertexts. The same backend process, however, holds the private key for the active round and can decrypt those ciphertexts. A database-only observer without the key has a different view from the backend operator; this distinction does not mitigate compromise of the backend process itself.

The benchmark does not use the preceding site/client roles. It generates all synthetic inputs in the benchmark process and performs training and aggregation in memory. No network payload, Paillier ciphertext, or real local database is involved in the methods comparison. The built-in synthetic encrypted example uses separate temporary demonstration sites and the encrypted round code, but its data and local training are generated inside the same application environment. None of these demonstrations should be taken as a simulated adversarial deployment.

## Appendix B. Benchmark execution outline and interpretation checklist

The following outline summarizes the benchmark implementation at a level intended to support independent review. It omits low-level library operations but preserves the order of data generation, model initialization, training, evaluation, and summary.

**Algorithm B1. Synthetic site-holdout benchmark.**

1. For repeat \(r\), seed the generator with the configured base seed plus \(r\).
2. Sample class centers, site offsets, and training-site class probabilities.
3. Generate 120 labeled subjects per site, two feature rows per subject, across three training sites and one synthetic held-out site.
4. Verify that generated subject identifiers are unique within each site and disjoint between training and held-out partitions.
5. Initialize a 13-by-4 parameter matrix from the repeat-specific initialization seed.
6. Train each local-only model for 36 epochs from that common initialization and evaluate each on the held-out site.
7. For FedAvg and FedProx, repeat 12 rounds: each training site runs three local epochs from the current global model; the coordinator computes a site-row-count-weighted mean.
8. For FedProx local updates, add the proximal gradient term with the fixed coefficient 0.05.
9. Train the centralized reference on concatenated training rows for 36 epochs from the common initialization.
10. Evaluate all methods on the held-out rows, calculate accuracy, macro-F1, recalls, and confusion matrices, and record model/dataset hashes.
11. Summarize the three repeats using arithmetic means and population standard deviations.

The benchmark is deterministic for fixed code, seeds, and numerical runtime. Reproduction should therefore begin by verifying the source revision and software versions, not by expecting a clinically interpretable result. A configuration digest indicates that the recorded parameter bundle matches; a data digest indicates byte-level identity of the generator output under the implementation. Neither digest validates the correctness of the generator's assumptions.

### B.1 Interpretation checklist for reporting scores

When reporting Table 2 or Table 3, the reader should keep the following questions visible:

- Is the result from synthetic features or real imaging? Here it is synthetic features.
- Were subjects or rows assigned to the partitions? Here two rows share a synthetic subject identifier, and the code checks subject-group separation.
- How many repeats support the reported dispersion? Three generated cohorts.
- Does the standard deviation capture patient-level uncertainty? No; it describes between-repeat variability in this artificial data-generation and initialization procedure.
- Did the reported method use the encrypted client protocol? Only the separate built-in synthetic encrypted demo does; the benchmark comparisons are in-process and unencrypted.
- Does the federated model update the image-inference model? No; the 52-parameter linear model is independent of the pretrained image classifier.
- Are the class names clinical diagnoses in the data? No; they are symbolic labels attached to generated vectors.
- Does the score establish generalization to another hospital? No; the held-out site is generated by the same code and distribution family.

These questions are not disclaimers appended to an otherwise clinical result; they define what the result measures. A paper abstract, poster, slide, or demonstration should retain the same boundaries as the detailed Methods section. In particular, replacing “generated held-out site” with “external hospital” would be factually inaccurate.

### B.2 Minimum additions before a real-data study

A future study using scans should add a protocol record with data-source authorization, dataset release or controlled-access identifier, site list and roles, scanner and sequence coverage, patient inclusion criteria, exclusion criteria, reference standard, label-adjudication workflow, missing-data handling, and image preprocessing. It should identify which model is being evaluated: the pretrained inference model, the local 12-statistic feature adapter, or a separately designed image architecture. These are not interchangeable experimental objects.

The statistical analysis plan should identify the unit of analysis and prevent correlated slices or repeat examinations from crossing training and evaluation sets. It should predefine primary and secondary metrics, class-specific error reporting, uncertainty estimation, calibration assessment, subgroup analyses, and any decision thresholds. A site-held-out design should disclose whether site distributions are used during development and whether the test site remains untouched during all model selection. Any imbalance or label uncertainty should be described rather than hidden by a single aggregate score.

The federated experiment should document client software versions, local training configuration, communication schedule, participant availability, encryption key lifecycle, role access, incident logging, and whether each participant independently validates its local data and labels. A paired centralized reference may be possible only if governance permits the relevant data access; when it is not possible, the comparison question should be adjusted rather than implying a centralized baseline that was never run. Results should be reviewed by clinical, privacy, security, and statistical stakeholders before external communication.

## Declarations

Complete and verify these statements with all authors and the target journal before submission.

- **Ethics approval and consent to participate:** The benchmark reported here used generated data and involved no human participants. [Confirm this statement against any additional analyses included in the final submission.]
- **Consent for publication:** Not applicable to the synthetic benchmark. [Confirm for the full manuscript.]
- **Data availability:** The benchmark data are generated by the code in `federated/benchmark.py`; no external or patient dataset was used for the reported results. State the final public repository or archive URL and software version if the project is released.
- **Code availability:** [Insert repository URL, release tag/commit, and license.]
- **Funding:** [Insert funding statement or “No specific funding was received,” if accurate.]
- **Competing interests:** [Insert verified declarations for all authors.]
- **Author contributions:** [Insert verified author roles.]
- **Acknowledgments:** [Insert if applicable.]

## References

[1] S. Gupta, M. Gupta, R. Kumar, and A. Abraham, “A Federated Learning and Explainable AI Framework for Privacy-Preserving Brain Tumor Diagnosis Using Multi-Institutional MRI Data,” *IEEE Access*, published Feb. 3, 2026. User-provided reference PDF. Verify the final volume, page range, and DOI against the IEEE record before submission.

[2] B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. A. y Arcas, “Communication-Efficient Learning of Deep Networks from Decentralized Data,” in *Proceedings of the 20th International Conference on Artificial Intelligence and Statistics*, PMLR, vol. 54, 2017, pp. 1273–1282.

[3] P. Paillier, “Public-Key Cryptosystems Based on Composite Degree Residuosity Classes,” in *Advances in Cryptology—EUROCRYPT ’99*, Lecture Notes in Computer Science, vol. 1592, 1999, pp. 223–238. doi: 10.1007/3-540-48910-X_16.

[4] T. Li, A. K. Sahu, M. Zaheer, M. Sanjabi, A. Talwalkar, and V. Smith, “Federated Optimization in Heterogeneous Networks,” in *Proceedings of Machine Learning and Systems*, vol. 2, 2020, pp. 429–450.

[5] K. Bonawitz et al., “Practical Secure Aggregation for Privacy-Preserving Machine Learning,” in *Proceedings of the 2017 ACM SIGSAC Conference on Computer and Communications Security*, 2017, pp. 1175–1191. doi: 10.1145/3133956.3133982.

[6] G. A. Kaissis, M. R. Makowski, D. Ruckert, and R. F. Braren, “Secure, Privacy-Preserving and Federated Machine Learning in Medical Imaging,” *Nature Machine Intelligence*, vol. 2, pp. 305–311, 2020. doi: 10.1038/s42256-020-0186-1.

[7] J. Rieke et al., “The Future of Digital Health with Federated Learning,” *npj Digital Medicine*, vol. 3, article 119, 2020. doi: 10.1038/s41746-020-00323-1.

[8] M. J. Mongan, L. Moy, and C. E. Kahn, Jr., “Checklist for Artificial Intelligence in Medical Imaging (CLAIM): A Guide for Authors and Reviewers,” *Radiology: Artificial Intelligence*, vol. 2, no. 2, e200029, 2020. doi: 10.1148/ryai.2020200029.
