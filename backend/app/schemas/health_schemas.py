from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

class DicomMetadataSchema(BaseModel):
    patient_id: str = Field(..., description="Patient Identifier")
    patient_name: str = Field("Jane Doe", description="Patient Full Name")
    patient_age: Optional[str] = Field("053Y", description="Patient Age")
    patient_sex: Optional[str] = Field("F", description="Patient Sex (M/F/O)")
    hospital_name: str = Field("City General Hospital - Oncology Center", description="Facility Name")
    attending_physician: str = Field("Dr. Sarah Jenkins, MD", description="Attending Physician")
    referring_physician: str = Field("Dr. Robert Vance, MD", description="Referring Physician")
    chief_complaint: str = Field("Persistent headaches & focal neurological deficit", description="Patient symptoms")
    study_date: Optional[str] = Field("2026-01-15", description="Study Acquisition Date")
    modality: str = Field("CT", description="Imaging Modality (CT, MG, MRI, X-RAY)")
    rows: int = Field(256, description="Image height in pixels")
    columns: int = Field(256, description="Image width in pixels")
    pixel_spacing: List[float] = Field(default_factory=lambda: [1.0, 1.0], description="Physical pixel dimensions in mm")
    slice_thickness: float = Field(1.0, description="Slice thickness in mm")
    rescale_slope: float = Field(1.0, description="Rescale Slope")
    rescale_intercept: float = Field(0.0, description="Rescale Intercept")
    photometric_interpretation: Optional[str] = Field(None, description="DICOM pixel display polarity")
    image_format: str = Field("DICOM", description="Source format: DICOM, PNG, JPG, etc.")
    is_deidentified: bool = Field(True, description="De-identification Flag")

class ShapFeatureImportance(BaseModel):
    feature_name: str
    contribution_score: float
    description: str

class RadiationPlanSchema(BaseModel):
    technique: str = Field("VMAT (Volumetric Modulated Arc Therapy)", description="Radiation delivery technique")
    clinical_intent: str = Field("Definitive Curative Radiotherapy", description="Treatment Intent")
    total_dose_gy: float = Field(60.0, description="Total prescribed dose in Grays")
    fractions: int = Field(30, description="Number of treatment fractions")
    dose_per_fraction_gy: float = Field(2.0, description="Dose per daily fraction")
    schedule: str = Field("5 daily fractions/week over 6 weeks", description="Fractionation schedule")
    target_volumes: Dict[str, str] = Field(default_factory=dict, description="GTV, CTV, PTV definitions")
    oar_constraints: Dict[str, str] = Field(default_factory=dict, description="Organ at Risk dose constraints")

class PredictionResultSchema(BaseModel):
    status: str = "success"
    dicom_metadata: DicomMetadataSchema
    primary_diagnosis: str
    confidence_score: float
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    model_name: str = ""
    model_source_url: str = ""
    risk_level: str = "Not assessed by classifier"
    tumor_stage: str = "Not assessed by classifier"
    snomed_code: str = "Not assigned"
    loinc_code: str = "Not assigned"
    shap_top_features: List[ShapFeatureImportance] = Field(default_factory=list)
    shap_heatmap_base64: str = ""
    target_contours_base64: str = ""
    dose_distribution_base64: str = ""
    radiation_plan: Optional[RadiationPlanSchema] = None
    tensor_shape: List[int]

class ChatMessage(BaseModel):
    role: str = Field(..., description="user or assistant or system")
    content: str = Field(..., description="Message text content")

class DoctorChatRequest(BaseModel):
    messages: List[ChatMessage]
    patient_id: Optional[str] = None
    diagnosis_context: Optional[Dict[str, Any]] = None

class PatientChatRequest(BaseModel):
    messages: List[ChatMessage]
    patient_id: Optional[str] = None
    diagnosis_summary: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    reply: str
    persona: str
    sources_used: List[str] = Field(default_factory=list)
