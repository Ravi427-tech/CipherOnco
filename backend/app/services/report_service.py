import datetime
import io
from typing import Any, Dict

from backend.app.schemas.health_schemas import PredictionResultSchema
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


class ReportService:
    def generate_fhir_diagnostic_report(self, prediction_data: PredictionResultSchema) -> Dict[str, Any]:
        meta = prediction_data.dicom_metadata
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        return {
            "resourceType": "DiagnosticReport",
            "id": f"fhir-research-output-{meta.patient_id.lower()}",
            "status": "preliminary",
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                    "code": "RAD",
                    "display": "Radiology"
                }]
            }],
            "code": {"text": f"Research image classification - {meta.modality}"},
            "subject": {
                "reference": f"Patient/{meta.patient_id}",
                "display": f"{meta.patient_name} (Age: {meta.patient_age}, Sex: {meta.patient_sex})"
            },
            "effectiveDateTime": now,
            "issued": now,
            "performer": [{"display": f"{meta.attending_physician} ({meta.hospital_name})"}],
            "conclusion": (
                f"Research-model class output: {prediction_data.primary_diagnosis} "
                f"({prediction_data.confidence_score}% model score). This is not a clinical diagnosis. "
                "No stage, risk assessment, or treatment plan was generated."
            ),
            "extension": [
                {
                    "url": "http://cipheronco.ai/fhir/StructureDefinition/research-model",
                    "valueString": f"{prediction_data.model_name} ({prediction_data.model_source_url})"
                },
                {
                    "url": "http://cipheronco.ai/fhir/StructureDefinition/class-scores",
                    "extension": [
                        {"url": label, "valueDecimal": score}
                        for label, score in prediction_data.class_probabilities.items()
                    ]
                }
            ]
        }

    def generate_pdf_report(self, prediction_data: PredictionResultSchema) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()
        meta = prediction_data.dicom_metadata

        title_style = ParagraphStyle(
            "ReportTitle", parent=styles["Heading1"], fontSize=17,
            textColor=colors.HexColor("#0F172A"), spaceAfter=3
        )
        subtitle_style = ParagraphStyle(
            "ReportSubtitle", parent=styles["Normal"], fontSize=10,
            textColor=colors.HexColor("#2563EB"), spaceAfter=10
        )
        heading_style = ParagraphStyle(
            "SectionHeader", parent=styles["Heading2"], fontSize=11,
            textColor=colors.HexColor("#1E3A8A"), spaceBefore=8, spaceAfter=5
        )
        body_style = styles["Normal"]
        body_style.fontSize = 9
        body_style.leading = 12

        elements = [
            Paragraph(f"<b>{meta.hospital_name.upper()}</b>", title_style),
            Paragraph("<b>RESEARCH IMAGE-CLASSIFICATION OUTPUT</b>", subtitle_style),
            HRFlowable(width="100%", thickness=2, color=colors.HexColor("#2563EB"), spaceAfter=10),
            Paragraph("Patient and image details", heading_style)
        ]
        details = [
            [Paragraph("<b>Patient:</b>", body_style), Paragraph(meta.patient_name, body_style),
             Paragraph("<b>Patient ID:</b>", body_style), Paragraph(meta.patient_id, body_style)],
            [Paragraph("<b>Study date:</b>", body_style), Paragraph(meta.study_date or "Not available", body_style),
             Paragraph("<b>Format / modality:</b>", body_style), Paragraph(f"{meta.image_format} ({meta.modality})", body_style)],
            [Paragraph("<b>Model:</b>", body_style), Paragraph(prediction_data.model_name, body_style),
             Paragraph("<b>Model source:</b>", body_style), Paragraph(prediction_data.model_source_url, body_style)]
        ]
        details_table = Table(details, colWidths=[85, 185, 90, 160])
        details_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5)
        ]))
        elements.extend([details_table, Spacer(1, 8), Paragraph("Model class scores", heading_style)])

        score_rows = [
            [Paragraph("<b>Class</b>", body_style), Paragraph("<b>Score (not calibrated)</b>", body_style)]
        ]
        score_rows.extend(
            [Paragraph(label, body_style), Paragraph(f"{score}%", body_style)]
            for label, score in prediction_data.class_probabilities.items()
        )
        score_table = Table(score_rows, colWidths=[260, 260])
        score_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFF6FF")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 5)
        ]))
        elements.extend([
            score_table,
            Spacer(1, 12),
            Paragraph(
                "<b>Research demonstration only.</b> This model is not validated for clinical use. "
                "Its model-card performance is self-reported and not independently verified here. "
                "Do not use this result to diagnose, stage, assess risk, or plan treatment.",
                body_style
            )
        ])

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()


report_service = ReportService()
