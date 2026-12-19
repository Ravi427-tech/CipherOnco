# CareAI Oncology Platform
> React + FastAPI oncology workflow prototype for education and research.

This is a local demonstration application, not a hospital-grade EHR or a medical device. Do not use it for diagnosis, treatment decisions, or real patient data.

The backend uses PostgreSQL when `DATABASE_URL` is configured; otherwise it falls back to the local SQLite demonstration database. On the first PostgreSQL startup, the backend creates the application tables and imports existing SQLite rows once, recording that migration in `app_migrations`. Keep a restorable database backup before migrating. Never configure real patient data in this prototype.

---

## 🌟 System Architecture & Modules

![Illustrated CareAI Oncology Platform system architecture](./docs/system-architecture-overview.svg)

### 1. Demo Patient Records
- The configured PostgreSQL database or local SQLite fallback stores demonstration records for:
  - **Patients**: Demographics, Blood Group, Allergies, Medical History, Family History, Active Medications, Doctor Notes.
  - **Doctors**: Multidisciplinary clinical oncology specialists.
  - **Appointments**: Scheduled radiation sessions, consultation meetings, follow-ups.
  - **Scans**: Multimodal scan archives (MRI, CT, DICOM, JPG, PNG).
  - **Treatments**: Clinician-entered plan drafts and review status; the app does not prescribe treatment.
  - **Symptoms**: Patient-reported symptoms and severity flags for clinician review; not medical triage.
  - **Reports**: Prototype PDF and FHIR-format exports, not official clinical reports.

### 2. Bounded Research Workflow
- **Scan classification**: pinned pretrained SigLIP 2 brain-MRI image classifier for research demonstration. It does not create segmentation, localization, staging, risk assessments, or treatment plans.
- **Knowledge lookup**: optional retrieval from operator-verified local references. No guideline corpus is bundled or automatically seeded.
- **Treatment planning**: blank clinician-authored drafts with completeness checks and **Approve / Modify / Reject** status actions.
- **Patient care**: neutral reminders and patient-reported symptoms. Generated content is not individualized medical advice or triage.
- **Reporting**: prototype PDF and FHIR-format exports; verify all content before external use.

### 3. Dedicated Doctor Workspace
- **Dashboard**: patient and workflow summaries derived from the local demo records.
- **Patient Management (EHR)**: Search, filter, view complete patient record, add new patient form.
- **Symptom review**: Patient-reported severity flags can be opened in the matching patient record or marked reviewed; review actions are written to the local audit log. Flags are not clinical triage.
- **Appointments**: View visits for the selected patient and record new consultation, follow-up, or imaging-review appointments. This prototype does not send appointment notifications.
- **Federated learning prototype**: Doctor-only workspace supports site credential provisioning, independent research-task rounds, a site-side client SDK, encrypted sample-weighted FedAvg, round metadata, and global model version records. It does not include validated clinical training adapters or use patient data.
- **Trial registry lookup and trends**: Doctor-only, condition-term search plus a live summary of up to 100 cancer studies sorted by registry last-update date. Trend counts describe only that fetched sample, not all registry records, and are not measures of popularity, study quality, or efficacy. Do not enter identifying patient information; results are not recommendations or eligibility determinations.
- **Scan Analysis**: Open and browse a DICOM series from selected instances or a study folder with slice scrolling, then run the pretrained four-class research classifier on one selected brain-MRI slice. Single raster images are also accepted. There is no scan-history selector.
- **Patient Progress**: symptom history shows recorded patient entries; it does not represent tumor response or treatment effectiveness.
- **Treatment Planning**: clinician-entered draft fields and **Approve**, **Modify**, **Reject** controls; no model-generated prescription. After approval or modification, the patient portal shows a printable advice slip with the plan and separately entered patient instructions. Internal clinical QA notes are not included in the patient response.
- **AI Clinical Copilot**: requires a configured supported model provider. It is not a substitute for clinical review.
- **Reports**: Generate research-output PDF and preliminary FHIR payloads. They are not diagnostic reports and do not include model-inferred staging or treatment plans.

### 4. Empathetic, Non-Technical Patient Portal
- **Strictly No Medical Physics**: No GTV, CTV, PTV, OAR, or complex physics formulas.
- **Home Dashboard**: Patient profile and appointments available in the demo records.
- **Symptom Monitoring**: Patient-entered symptoms and severity flags; high values prompt clinician review, not automated medical triage.
- **Symptom Journal**: Shows recorded entries and hides when there are no valid entries.
- **Appointments**: Upcoming visits, consultation schedules, session reminders.
- **AI Care Companion**: 24/7 empathetic assistant for lifestyle, diet, appointment preparation, and emotional support.

---

## 🚀 How to Run

### Option 1: Run Modern React.js + FastAPI Platform (Recommended)
```powershell
# Double-click or run:
.\Launch_React_App.bat
```
Or start manually:
```powershell
# Terminal 1: Run FastAPI Backend
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Run React Frontend
cd frontend-react
npm run dev
```
Open **`http://localhost:5173`** in your browser. API Documentation at `http://127.0.0.1:8000/docs`.

The React app includes phone-number/OTP sign-in, profile information, preferences, and sign-out. Local demo accounts work without Twilio: patient phone `+1 555 019 2834` with OTP `123456`, or doctor phone `+1 555 234 5678` with OTP `654321`. These fixed, publicly displayed codes are only for trying the sample app; they send no SMS and are not suitable authentication for a deployment. Other patient and doctor accounts require configured Twilio Verify SMS.

### PostgreSQL storage

Install and start PostgreSQL, create an application database and a least-privilege application role, then set the connection string in the private project-root `.env` file:

```dotenv
DATABASE_URL=postgresql://careai_app:URL_ENCODED_PASSWORD@127.0.0.1:5432/careai_oncology
```

Use your own database name, role, password, host, and port. URL-encode special characters in the password. Do not paste database credentials into chat, frontend code, or committed files. The backend creates its schema and attempts a one-time import of the existing `careai_oncology.db` on first startup with this setting. It does not drop or overwrite existing PostgreSQL rows; primary-key conflicts are kept as-is. Review the imported row counts and application behavior before treating migration as complete. Restart FastAPI after changing `DATABASE_URL`. Without this setting, the application continues using SQLite.

Configure Twilio Verify in the project-root `.env` file for real SMS delivery:

```dotenv
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_VERIFY_SERVICE_SID=VA...
```

Create a Twilio Verify service and use a Twilio account that can send to the destination phone numbers. Keep these credentials private; do not commit `.env`. Only phone numbers linked to a patient or doctor record can request an OTP. Patient sign-in associates the phone number with the matching record; doctor profiles are listed in `backend/app/db/seed_data.py`. API routes require signed bearer sessions, enforce patient-record ownership where applicable, and revoke sessions on sign-out. Configure a long random `ACCESS_TOKEN_SECRET` and `ACCESS_TOKEN_TTL_SECONDS` in `.env`; the built-in secret is for local development only. These controls do not make this prototype production-ready or compliant with healthcare privacy regulations.

The scan viewer uses Cornerstone3D to display single-frame DICOM instances as a slice stack. When a doctor selects a patient, the portal automatically looks for studies in the configured DICOMweb PACS using that patient’s registered ID. If the PACS returns no ID match, it tries the registered name and only accepts exact name matches whose PACS Patient ID is either absent or matches the registered ID. Doctors can inspect studies/series and open a series in the viewer without manually selecting or re-uploading the scan file. PACS access is doctor-only and proxied through FastAPI; configure `PACS_DICOMWEB_URL` in the private backend `.env` file with the DICOMweb root URL. The integration uses QIDO-RS for study/series/instance search and WADO-RS for DICOM retrieval. Configure one supported upstream authentication method with `PACS_DICOMWEB_BEARER_TOKEN` or the pair `PACS_DICOMWEB_USERNAME` and `PACS_DICOMWEB_PASSWORD`; never put credentials in frontend code or commit them. For automatic matching, the scan-center should save the same registered Patient ID (and, where available, the registered name) into DICOM demographics. PACS is optional: without configuration, the portal reports it unavailable. Retrieved instances are held in browser memory for viewing, not added to the local scan database. Series are limited to 250 instances and 512 MB in the browser. The existing research classifier sends only the selected slice to this app's analysis API when the doctor explicitly starts analysis. The browser viewer does not support enhanced multi-frame DICOM objects; export them as individual single-frame instances. Raster PNG/JPG/TIFF/BMP files remain supported as single images. Classification uses the pinned [PrithivMLmods BrainTumor-Classification-Mini](https://huggingface.co/prithivMLmods/BrainTumor-Classification-Mini) SigLIP 2 model and its Hugging Face image processor. The model card reports 99.18% test accuracy on 5,712 images; this is the uploader's result on its dataset, not independently reproduced or validated by this application and does not establish performance on clinical DICOM data. The model is research/educational only; its scores are uncalibrated and must not guide diagnosis or treatment. A generic image file cannot establish that it is a brain MRI. Non-MR DICOM inputs are rejected. First inference downloads the model weights and processor configuration; later runs use the local Hugging Face cache.

### Federated learning prototype

The doctor-only **Federated Learning** workspace exposes three separate research tracks: four-class brain MRI classification (matching the current classifier's labels), brain-tumor segmentation, and treatment-response prediction. They are independent tasks and their model updates are never combined across tracks. The task names are not ready-made models: each participating hospital must supply and validate a local training adapter, compatible architecture, labeled local dataset, and evaluation process. No adapter for the existing pretrained image classifier, segmentation, or outcomes is included yet.

The coordinator implements a bounded FedAvg protocol demonstration:

1. A doctor provisions each research site in the workspace. The site token is displayed once; only its SHA-256 hash is stored. Deliver the token through a site-approved secret-management channel.
2. A doctor starts a task-specific round. The current demo limits model vectors to 256 scalar parameters; it is not suitable for the project's image model or a clinical segmentation network.
3. The site operator runs the `federated.training_client.run_site_round` SDK against an HTTPS coordinator URL and supplies a site-local adapter. The adapter receives the task ID and initial parameters, reads/trains only on data at that site, then returns local parameters and a local sample count. The SDK sends Paillier-encrypted weighted parameters and an encrypted sample count. It never sends patient records or raw training examples.
4. The coordinator adds the encrypted updates and decrypts only the combined weighted mean to create a versioned parameter vector. Per-site ciphertexts are stored in the database; raw model parameters and data are not. Round and model metadata are visible in the dashboard.

For a complete no-setup walkthrough, choose **Brain MRI four-class classification** and click **Train encrypted synthetic MRI example**. The demo trains a 12-feature/four-class softmax research model locally on two different generated site cohorts for three FedAvg rounds. For each round, each site's weighted parameter vector and example count are Paillier-encrypted, aggregated, and used to create a versioned model. The returned summary reports accuracy and macro-F1 on a separate generated held-out site, per-round scores, class recalls, and the generated dataset hash. Use **Download JSON report** for detailed run provenance or **Download metrics CSV** for spreadsheet-friendly round and recall metrics. These downloads do not contain model weights; the latest result summary is retained only in the current browser tab. Temporary synthetic site identities and encrypted update rows are removed after the run; completed round and model-version metadata remain. This is not MRI-pixel training: the inputs are generated numerical features and the simulated clients run in the same backend process. The measured metrics are only a software/method demonstration, not clinical evidence.

The normal **Start encrypted FedAvg round** action remains disabled until enough real site entries are active. It then remains `collecting` until those site operators install and run their own compatible local training adapters. A collecting round is not complete until the minimum site updates arrive. No real MRI classifier adapter, image preprocessing contract, or governed clinical dataset is supplied by this repository.

### Connecting scanned images to local federated training

After a doctor analyzes a brain-MRI slice, the scan result panel allows a doctor to confirm its ground-truth class (`No Tumor`, `Glioma`, `Meningioma`, or `Pituitary`). A classifier prediction is never copied into the confirmed-label field automatically. Confirmation is recorded in the local `scans` row and the audit log; only confirmed rows are eligible for the site's next local training run. The dashboard shows the site's total, confirmed, and awaiting-review counts. The coordinator does not receive scan images or labels.

Each app installation is treated as a site's local store. An enrolled site operator starts an active 52-parameter brain-MRI round, then runs the client locally with the site's one-time provisioned credentials:

```python
import os

from backend.app.agents.site_scan_training import create_local_brain_mri_training_adapter
from federated.training_client import run_site_round

result = run_site_round(
    "https://coordinator.example/api/v1/federated-learning",
    os.environ["FL_ROUND_ID"],
    os.environ["FL_SITE_ID"],
    os.environ["FL_SITE_TOKEN"],
    create_local_brain_mri_training_adapter(local_epochs=3),
)
```

The adapter reads only this installation's locally stored, doctor-confirmed scan previews. It derives 12 simple image-statistic research features, trains a small 52-parameter softmax classifier locally, then the SDK encrypts the sample-weighted parameters and count. At least `FL_MIN_LOCAL_EXAMPLES` confirmed scans are required. Each participating site must run its own client; simply confirming labels or starting a round does not send or centrally pool any scans.

This adapter is a starter integration, not the existing pretrained SigLIP model: it does not fine-tune SigLIP, and its federated weights are not currently used by the scan-prediction screen. The feature extractor, labels, and model need scientific validation on appropriately governed MRI data before research interpretation. Do not enter non-MRI images into this task. The demo must not be used for diagnosis, care decisions, or clinical deployment.

### Reproducible benchmark

The dashboard also provides a separate synthetic benchmark for comparing **local-only**, **FedAvg**, **FedProx**, and a **centralized reference**. Each repeat independently generates a four-class dataset with 12 numerical features, label skew and feature shifts across three synthetic training sites, and a fourth synthetic site held out for evaluation. Each repeat uses its own dataset-generation and model-initialization seed; two rows per synthetic subject remain together, site identity is held out, and code checks subject overlap. The benchmark reports mean/std for macro-F1 and accuracy across generated cohorts, per-class recall, confusion matrices, synthetic sample distributions, per-repeat dataset and model hashes, aggregate dataset hash, configuration hash (including runtime versions), and a model-card-style limitations summary. This variability is only across the chosen synthetic generator and seeds; it is not a confidence interval over patients/sites, nor evidence about clinical populations. Experiment results are saved in the `federated_experiments` table; the generator does not download data or store patient records.

This benchmark is an **in-process methods comparison**, not a networked federation: it does not encrypt the benchmark's in-memory updates and does not use the site's Paillier protocol endpoints. The feature vectors are generated mathematical proxies, not MRI pixel data, medical radiomics, or real hospital observations. Even if benchmark scores are high, they say nothing about classifier performance on real scans or patients. Results must not be presented as clinical evidence. The reported standard deviation varies model initialization only, not data partitions or patients. Neither Flower nor NVIDIA FLARE is integrated; the current coordinator and benchmark are small project-owned demonstrations, not a production FL framework. The actual four-class image model, segmentation, and outcome-prediction tracks still need distinct, approved datasets and separately implemented/validated site-local training adapters.

This is **not production secure aggregation**. The same backend process creates and holds the ephemeral Paillier private key during a round, so its operator could decrypt individual updates. The round key is not persisted; a backend restart fails any collecting round. There are no range proofs against a malicious enrolled client, no differential privacy, no independent/threshold key custody, clinical dataset validation, model performance metrics, model signing, approval workflow, or deployment integration. Participant identities/counts and other metadata may be sensitive. Do not connect real patient data or use these artifacts for diagnosis or treatment.

For local exploration, install the project requirements, sign in as a doctor, open **Federated Learning**, enroll at least two test sites, and create a round. Site-side requests must use HTTPS; deploy the API behind a trusted TLS terminator and configure a valid certificate before connecting remote clients. A local adapter has the following interface:

```python
def train_locally(task_id, initial_parameters):
    # Load the task's data and labels from this site's protected storage.
    # Train and validate only inside the site boundary.
    return updated_parameters, local_example_count
```

Pass that function to `run_site_round("https://coordinator.example/api/v1/federated-learning", round_id, site_id, site_token, train_locally)`. This SDK is a protocol hook, not a supplied medical training algorithm. The currently supported application inference model remains the separate pretrained research classifier described above; federated rounds do not update or deploy it.

A real multi-hospital deployment additionally requires independent site operations, verified enrollment and credential rotation, a reviewed secure-aggregation/threshold-decryption protocol, TLS and network controls, replay/range defenses, privacy and governance approval, task-specific clinical datasets and evaluation, reproducible model artifacts, human approval, and regulatory review. Have security, privacy, clinical, and legal teams assess those controls before connecting any real site.

Set the DICOMweb connection in the backend `.env` file, for example:

```dotenv
PACS_DICOMWEB_URL=https://your-pacs.example/dicom-web/
PACS_DICOMWEB_BEARER_TOKEN=
PACS_DICOMWEB_USERNAME=
PACS_DICOMWEB_PASSWORD=
```

Use only the authentication method configured by your PACS administrator, keep its secret private, and restart FastAPI after changing configuration. The PACS endpoint and credentials have not been supplied for this project yet, so the live connection is inactive until configured. Test only with de-identified or synthetic studies; this prototype is not cleared for real patient data.

The DICOM viewer supports slice-stack navigation, zoom, pan, and display inversion. DICOM VOI LUT/window metadata is used for classifier preprocessing when present; otherwise the selected slice is normalized using robust per-slice percentiles, respecting MONOCHROME1 polarity. The AI classifier analyzes only the currently selected individual slice; it does not analyze the full volume. This prototype does not provide diagnostic-grade image interpretation, calibrated measurements, lesion segmentation, or treatment planning from scan pixels. The patient progress chart plots each recorded symptom separately, averages only repeated entries for the same symptom on the same day, and leaves unreported days blank.

The React + FastAPI application above is the supported application. A legacy Streamlit source file may remain in the repository, but it is not the supported or maintained user interface.
