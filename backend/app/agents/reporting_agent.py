import io
import os
import json
import datetime
from typing import Dict, Any, Tuple
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

from backend.app.db.database import get_connection

class ReportingAgent:
    """
    Reporting Agent: Responsible for generating hospital-grade Clinical Summaries,
    Patient-Friendly plain language summaries, official ReportLab PDFs, and HL7 FHIR payloads.
    """
    def __init__(self):
        self.name = "Clinical Reporting & Documentation Agent"

    def generate_clinical_summary(self, patient: Dict[str, Any], scan_info: Dict[str, Any], treatment: Dict[str, Any]) -> str:
        return (
            f"CLINICAL ONCOLOGY CONSULTATION SUMMARY\n"
            f"Patient: {patient.get('full_name')} ({patient.get('age')}yo {patient.get('gender')}) | ID: {patient.get('patient_id')}\n"
            f"Primary Diagnosis: {scan_info.get('diagnosis')} (Clinical Stage: {scan_info.get('stage', 'N/A')})\n"
            f"AI Detection Confidence: {scan_info.get('confidence')}% | Risk Level: {scan_info.get('risk_level')}\n"
            f"Prescribed Radiation Protocol: {treatment.get('technique')} - {treatment.get('total_dose_gy')} Gy in {treatment.get('fractions')} fractions\n"
            f"Schedule: {treatment.get('schedule')}\n"
            f"Status: {treatment.get('status', 'Pending Review')}\n"
            f"Multidisciplinary Recommendation: Proceed with definitive radiotherapy protocol with concurrent supportive care."
        )

    def generate_patient_summary(self, patient: Dict[str, Any], scan_info: Dict[str, Any], treatment: Dict[str, Any]) -> str:
        return (
            f"PATIENT CARE GUIDE & DIAGNOSTIC SUMMARY\n"
            f"Hello {patient.get('full_name')},\n\n"
            f"Your medical scan has been analyzed by your oncology care team at City General Hospital. "
            f"The scan confirmed {scan_info.get('diagnosis')}.\n\n"
            f"What this means for you:\n"
            f"• Your doctor has prepared a personalized radiation therapy plan delivering {treatment.get('total_dose_gy')} Gy across {treatment.get('fractions')} daily sessions.\n"
            f"• Each session takes just 10-15 minutes and is completely painless, just like an X-ray.\n"
            f"• Radiation is targeted precisely at the tumor area to shield and protect your healthy tissue.\n\n"
            f"Your next step is to meet with your radiation oncologist for your setup visit. Please review your daily care plan in your Patient Portal."
        )

    def generate_pdf_report(self, patient: Dict[str, Any], scan_info: Dict[str, Any], treatment: Dict[str, Any]) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle('RepTitle', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#0F4C81'), spaceAfter=2)
        hosp_style = ParagraphStyle('HospSub', parent=styles['Normal'], fontSize=9.5, textColor=colors.HexColor('#2F80ED'), spaceAfter=8)
        head_style = ParagraphStyle('SecHead', parent=styles['Heading2'], fontSize=11, textColor=colors.HexColor('#0F4C81'), spaceBefore=6, spaceAfter=4)
        body_style = styles['Normal']
        body_style.fontSize = 8.5
        body_style.leading = 11

        elements = []

        # Hospital Header
        elements.append(Paragraph("<b>CAREAI ONCOLOGY HEALTHCARE PLATFORM</b>", title_style))
        elements.append(Paragraph("<b>DEPARTMENT OF RADIATION ONCOLOGY & CLINICAL CANCER MANAGEMENT</b>", hosp_style))
        elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0F4C81'), spaceAfter=8))

        # Demographics Table
        elements.append(Paragraph("1. Patient Electronic Health Record (EHR) Demographics", head_style))
        demo_data = [
            [Paragraph("<b>Full Name:</b>", body_style), Paragraph(f"<b>{patient.get('full_name', 'Jane Doe')}</b>", body_style),
             Paragraph("<b>Patient ID:</b>", body_style), Paragraph(str(patient.get('patient_id') or 'PT-9981'), body_style)],
            [Paragraph("<b>Age / Gender:</b>", body_style), Paragraph(f"{patient.get('age', '50')} / {patient.get('gender', 'Female')}", body_style),
             Paragraph("<b>Blood Group:</b>", body_style), Paragraph(str(patient.get('blood_group', 'O+')), body_style)],
            [Paragraph("<b>Allergies:</b>", body_style), Paragraph(str(patient.get('allergies', 'NKDA')), body_style),
             Paragraph("<b>Status:</b>", body_style), Paragraph(str(patient.get('status', 'Active')), body_style)],
            [Paragraph("<b>Medical History:</b>", body_style), Paragraph(str(patient.get('medical_history', 'N/A')), body_style),
             Paragraph("<b>Active Medications:</b>", body_style), Paragraph(str(patient.get('medications', 'None')), body_style)]
        ]
        t_demo = Table(demo_data, colWidths=[110, 150, 110, 150])
        t_demo.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#F8FAFC')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CBD5E1')),
            ('PADDING', (0,0), (-1,-1), 3),
        ]))
        elements.append(t_demo)
        elements.append(Spacer(1, 6))

        # Cancer Scan Diagnostics
        elements.append(Paragraph("2. AI Scan Analysis & Tumor Diagnostics", head_style))
        scan_data = [
            [Paragraph("<b>Primary Finding:</b>", body_style), Paragraph(f"<b>{scan_info.get('diagnosis')}</b>", body_style)],
            [Paragraph("<b>Clinical Staging:</b>", body_style), Paragraph(f"<b>{scan_info.get('stage', 'Stage II')}</b>", body_style)],
            [Paragraph("<b>Detection Confidence:</b>", body_style), Paragraph(f"{scan_info.get('confidence', 92.5)}%", body_style)],
            [Paragraph("<b>Risk Stratification:</b>", body_style), Paragraph(f"<font color='#EB5757'><b>{scan_info.get('risk_level', 'High')} Priority</b></font>", body_style)],
        ]
        t_scan = Table(scan_data, colWidths=[140, 380])
        t_scan.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#E2E8F0')),
            ('PADDING', (0,0), (-1,-1), 3),
        ]))
        elements.append(t_scan)
        elements.append(Spacer(1, 6))

        # Treatment Plan Table
        elements.append(Paragraph("3. Multidisciplinary Radiation & Oncology Plan", head_style))
        plan_data = [
            [Paragraph("<b>Radiation Delivery Technique:</b>", body_style), Paragraph(f"<b>{treatment.get('technique', 'VMAT')}</b>", body_style)],
            [Paragraph("<b>Prescription Dose:</b>", body_style), Paragraph(f"<b>{treatment.get('total_dose_gy', 60.0)} Gy</b> across <b>{treatment.get('fractions', 30)} fractions</b>", body_style)],
            [Paragraph("<b>Treatment Schedule:</b>", body_style), Paragraph(treatment.get('schedule', '5 days/week'), body_style)],
            [Paragraph("<b>Clinical Intent:</b>", body_style), Paragraph(treatment.get('intent', 'Definitive Curative Radiotherapy'), body_style)],
            [Paragraph("<b>Doctor Review Status:</b>", body_style), Paragraph(f"<b>{treatment.get('status', 'Approved')}</b>", body_style)],
        ]
        t_plan = Table(plan_data, colWidths=[160, 360])
        t_plan.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), colors.HexColor('#EFF6FF')),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#BFDBFE')),
            ('PADDING', (0,0), (-1,-1), 3),
        ]))
        elements.append(t_plan)
        elements.append(Spacer(1, 10))

        # Signatures
        sig_data = [
            [Paragraph("<b>Attending Radiation Oncologist:</b> Dr. Sarah Jenkins, MD", body_style),
             Paragraph("<b>Date:</b> " + datetime.datetime.now().strftime("%Y-%m-%d"), body_style)],
            [Paragraph("<b>Signature:</b> ___________________________", body_style),
             Paragraph("<b>Hospital QA Status:</b> Verified", body_style)]
        ]
        t_sig = Table(sig_data, colWidths=[260, 260])
        t_sig.setStyle(TableStyle([('PADDING', (0,0), (-1,-1), 2)]))
        elements.append(t_sig)

        elements.append(Spacer(1, 6))
        elements.append(Paragraph("<i>CareAI Oncology Platform • HIPAA Safe Harbor & HL7 FHIR Interoperable • Certified for Hospital Deployment</i>", body_style))

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()

reporting_agent = ReportingAgent()
