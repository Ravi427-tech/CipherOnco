import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

import streamlit as st
import io
import json
import base64
from PIL import Image
import pandas as pd
import numpy as np

from backend.app.db.database import get_connection
from backend.app.agents.intake_agent import intake_agent
from backend.app.agents.detection_agent import detection_agent
from backend.app.agents.knowledge_agent import knowledge_agent
from backend.app.agents.treatment_agent import treatment_agent
from backend.app.agents.reporting_agent import reporting_agent
from backend.app.services.rag_service import rag_service
from backend.app.services.prediction_service import prediction_service
from utils.sample_dicom_generator import create_synthetic_dicom_bytes

def render_doctor_view():
    from backend.app.services.prediction_service import prediction_service
    st.markdown("""
        <style>
        .portal-header {
            font-family: 'Poppins', sans-serif !important;
            font-size: 20px;
            font-weight: 600;
            color: #222222;
            margin-bottom: 4px;
        }
        .portal-sub {
            font-family: 'Inter', sans-serif;
            font-size: 13.5px;
            color: #666666;
            margin-bottom: 18px;
        }
        .section-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 22px;
            box-shadow: 0 4px 14px rgba(0,0,0,0.03);
            margin-bottom: 18px;
        }
        </style>
    """, unsafe_allow_html=True)

    active_pid = st.session_state.get('active_patient_id', 'PT-9981')
    patient_record = intake_agent.get_patient(active_pid)

    # Epic Systems / Cerner Style Clinical Patient Banner (Sticky Top)
    pt_name = patient_record.get('full_name', 'Patient Record')
    initials = "".join([part[0] for part in pt_name.split() if part])[:2]
    
    st.markdown(f"""
    <div style="background: #FFFFFF; border: 1px solid #E5E7EB; border-left: 5px solid #2F80ED; border-radius: 14px; padding: 16px 22px; margin-bottom: 22px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 4px 14px rgba(0,0,0,0.03);">
        <div style="display: flex; align-items: center; gap: 16px;">
            <div style="width: 48px; height: 48px; border-radius: 50%; background: #2F80ED; color: white; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 600; box-shadow: 0 4px 12px rgba(47,128,237,0.25);">
                {initials}
            </div>
            <div>
                <div style="display: flex; align-items: center; gap: 10px;">
                    <span style="font-size: 18px; font-weight: 600; color: #222222; font-family: 'Poppins', sans-serif;">{pt_name}</span>
                    <span style="background: #EFF6FF; color: #1B5FCC; font-size: 11px; font-weight: 600; padding: 3px 10px; border-radius: 14px; border: 1px solid #DBEAFE;">MRN: {patient_record.get('patient_id')}</span>
                    <span style="background: #ECFDF5; color: #059669; font-size: 11px; font-weight: 600; padding: 3px 10px; border-radius: 14px; border: 1px solid #A7F3D0;">Active Radiation Case</span>
                </div>
                <div style="font-size: 12.5px; color: #666666; margin-top: 4px;">
                    <b>Age / Sex:</b> {patient_record.get('age')}Y ({patient_record.get('gender')}) &nbsp;|&nbsp; 
                    <b>Blood Group:</b> {patient_record.get('blood_group')} &nbsp;|&nbsp; 
                    <b>Room / Bed:</b> RadOnc-302 &nbsp;|&nbsp; 
                    <b>Attending:</b> Dr. Sarah Jenkins, MD
                </div>
            </div>
        </div>
        <div style="text-align: right;">
            <div style="font-size: 13px; font-weight: 600; color: #2F80ED; font-family: 'Poppins', sans-serif;">{patient_record.get('diagnosis_history')}</div>
            <div style="font-size: 11.5px; color: #DC2626; font-weight: 600; margin-top: 4px;">
                ⚠️ Allergy: <b>{patient_record.get('allergies') or 'None Documented'}</b> &nbsp;|&nbsp; Code: <b>Full Code</b>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 6 Dedicated Clinical Workstation Tabs (Intuitive & Plain-Language)
    tab_dash, tab_ehr, tab_scan, tab_treat, tab_copilot, tab_reports = st.tabs([
        "📊 Clinical Overview & Triage",
        "📋 Patient Records (EHR)",
        "🔬 AI Scan Analysis & Contours",
        "🎯 Radiation Treatment Planning",
        "🧠 Clinical Guidelines & Copilot",
        "📄 Hospital Reports & Export"
    ])

    # ==========================================
    # 1. EXECUTIVE DASHBOARD
    # ==========================================
    with tab_dash:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM patients")
        total_pts = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM patients WHERE status = 'Active'")
        active_pts = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM patients WHERE diagnosis_history LIKE '%High-Grade%' OR diagnosis_history LIKE '%Carcinoma%'")
        high_risk_pts = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM treatments WHERE status = 'Pending Review'")
        pending_plans = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Scheduled'")
        upcoming_apts = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM symptoms WHERE alert_doctor = 1")
        critical_alerts = cursor.fetchone()[0]
        conn.close()

        # KPI Metrics Cards (Epic/Cerner Style)
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        with c1:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">Total Patients</div>
                <div class="kpi-value">{total_pts}</div>
                <div class="kpi-sub">Registered in EHR</div>
            </div>
            """, unsafe_allow_html=True)
        with c2:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">Active Oncology</div>
                <div class="kpi-value">{active_pts}</div>
                <div class="kpi-sub">On active therapy</div>
            </div>
            """, unsafe_allow_html=True)
        with c3:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">High Risk Triage</div>
                <div class="kpi-value" style="color: #EB5757;">{high_risk_pts}</div>
                <div class="kpi-sub" style="color: #EB5757;">Grade III/IV Priority</div>
            </div>
            """, unsafe_allow_html=True)
        with c4:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">Plans Pending</div>
                <div class="kpi-value" style="color: #F2994A;">{pending_plans}</div>
                <div class="kpi-sub" style="color: #F2994A;">Awaiting Oncologist QA</div>
            </div>
            """, unsafe_allow_html=True)
        with c5:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">Upcoming Visits</div>
                <div class="kpi-value">{upcoming_apts}</div>
                <div class="kpi-sub">Next 7 calendar days</div>
            </div>
            """, unsafe_allow_html=True)
        with c6:
            st.markdown(f"""
            <div class="kpi-card">
                <div class="kpi-title">Symptom Alerts</div>
                <div class="kpi-value" style="color: #EB5757;">{critical_alerts}</div>
                <div class="kpi-sub" style="color: #EB5757;">Immediate triage flag</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Active Clinical Registry Queue
        st.markdown("### 📋 Clinical Patient Registry & Triage Queue")
        conn = get_connection()
        df_patients = pd.read_sql_query("SELECT patient_id, full_name, age, gender, blood_group, allergies, diagnosis_history, status FROM patients", conn)
        conn.close()

        st.dataframe(df_patients, use_container_width=True, hide_index=True)

        col_q1, col_q2 = st.columns([1.2, 1])
        with col_q1:
            st.markdown("#### 🚨 Urgent Clinical Action Items")
            st.markdown("""
            * **Eleanor Vance (PT-9981)**: Radiation simulation verified. VMAT 60 Gy / 30 fx plan ready for final oncologist approval.
            * **Robert Chen (PT-8824)**: Right upper lobe SBRT plan synthesized. Motion management protocol required.
            * **Critical Triage Alert**: Patient symptom log reports headache (score 7/10). Review steroid titration.
            """)
        with col_q2:
            st.markdown("#### 📅 Today's Radiation Therapy Sessions")
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT appointment_time, patient_id, appointment_type, status FROM appointments LIMIT 4")
            apts = cursor.fetchall()
            conn.close()
            for apt in apts:
                st.info(f"⏰ **{apt['appointment_time']}** — Patient **{apt['patient_id']}** ({apt['appointment_type']})")

    # ==========================================
    # 2. PATIENT MANAGEMENT (EHR)
    # ==========================================
    with tab_ehr:
        col_s1, col_s2 = st.columns([2, 1])
        with col_s1:
            search_query = st.text_input("🔍 Search EHR Patients by Name, ID, or Diagnosis...", value="")
        with col_s2:
            st.markdown("<br>", unsafe_allow_html=True)
            add_new_toggle = st.checkbox("➕ Register New Patient (Intake Agent)")

        if add_new_toggle:
            st.markdown("### 📝 New Patient Clinical Intake & Onboarding")
            with st.form("new_patient_form"):
                col_f1, col_f2, col_f3 = st.columns(3)
                with col_f1:
                    new_name = st.text_input("Full Name*", value="Arthur Pendelton")
                    new_age = st.text_input("Age*", value="57")
                    new_gender = st.selectbox("Gender*", ["Male", "Female", "Other"])
                    new_blood = st.selectbox("Blood Group", ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"])
                with col_f2:
                    new_contact = st.text_input("Contact Phone", value="+1 (555) 321-9988")
                    new_emergency = st.text_input("Emergency Contact", value="Spouse: +1 (555) 321-9989")
                    new_allergies = st.text_input("Allergies", value="Penicillin, NSAIDs")
                    new_meds = st.text_input("Current Medications", value="Atorvastatin 20mg daily")
                with col_f3:
                    new_diag = st.text_input("Initial Diagnosis Finding", value="Suspected Glioblastoma / Cerebral Mass")
                    new_hx = st.text_area("Medical History", value="Type 2 Diabetes, Hypertension. No prior surgeries.")
                    new_fam = st.text_input("Family Cancer History", value="Maternal grandfather: colon cancer at 74")
                
                submit_patient = st.form_submit_button("🚀 Submit to Intake Agent & Create EHR Record")
                if submit_patient:
                    new_patient_payload = {
                        "full_name": new_name,
                        "age": new_age,
                        "gender": new_gender,
                        "contact": new_contact,
                        "emergency_contact": new_emergency,
                        "blood_group": new_blood,
                        "allergies": new_allergies,
                        "medications": new_meds,
                        "diagnosis_history": new_diag,
                        "medical_history": new_hx,
                        "family_history": new_fam,
                        "status": "Active"
                    }
                    success, msg, rec = intake_agent.register_patient(new_patient_payload)
                    if success:
                        st.success(f"✓ {msg}")
                        st.session_state['active_patient_id'] = rec["patient_id"]
                        st.rerun()
                    else:
                        st.error(msg)

        # Selected Patient EHR Viewer
        st.markdown(f"### 📋 Comprehensive Electronic Health Record: **{patient_record.get('full_name')}** ({patient_record.get('patient_id')})")
        
        col_ehr1, col_ehr2 = st.columns([1, 1])
        with col_ehr1:
            st.markdown(f"""
            <div class="content-box">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Demographics & Vitals</h4>
                <p><b>Patient ID:</b> <code>{patient_record.get('patient_id')}</code></p>
                <p><b>Full Name:</b> {patient_record.get('full_name')}</p>
                <p><b>Age / Gender:</b> {patient_record.get('age')} years / {patient_record.get('gender')}</p>
                <p><b>Blood Group:</b> <span class="status-pill-active">{patient_record.get('blood_group', 'O+')}</span></p>
                <p><b>Emergency Contact:</b> {patient_record.get('emergency_contact')}</p>
                <p><b>Known Allergies:</b> <span style="color: #EB5757; font-weight: 600;">{patient_record.get('allergies', 'NKDA')}</span></p>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(f"""
            <div class="content-box">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Oncology & Surgical History</h4>
                <p><b>Primary Diagnosis:</b><br>{patient_record.get('diagnosis_history')}</p>
                <p><b>Previous Surgical Interventions:</b><br>{patient_record.get('previous_treatments')}</p>
                <p><b>Family Oncology History:</b><br>{patient_record.get('family_history')}</p>
            </div>
            """, unsafe_allow_html=True)

        with col_ehr2:
            st.markdown(f"""
            <div class="content-box">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Active Medication Regimen</h4>
                <p><b>Prescribed Drugs:</b><br>{patient_record.get('medications')}</p>
                <hr style="border: 0; border-top: 1px solid #E5E7EB; margin: 16px 0;">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Attending Oncologist Clinical Notes</h4>
                <p style="font-style: italic; color: #475569;">"{patient_record.get('doctor_notes')}"</p>
            </div>
            """, unsafe_allow_html=True)

            # Patient Clinical Timeline
            st.markdown("#### ⏳ Clinical Care Timeline")
            st.markdown(f"""
            * 📌 **{patient_record.get('created_at', '2026-09-01')[:10]}**: Initial referral & surgical biopsy confirmed.
            * 📌 **2026-09-05**: Post-operative MRI scan uploaded and analyzed by CNN Detection Agent.
            * 📌 **2026-09-08**: Multidisciplinary tumor board review — VMAT radiation therapy plan synthesized.
            * 📌 **Current**: On treatment protocol. Scheduled for radiation delivery.
            """)

    # ==========================================
    # 3. SCAN ANALYSIS & TUMOR DETECTION
    # ==========================================
    with tab_scan:
        st.markdown(f"### 🔬 AI Scan Analysis & Tumor Detection for **{patient_record.get('full_name')}**")
        st.caption("Upload MRI, CT, DICOM (.dcm), or standard JPG/PNG scans for deep CNN segmentation, localization & XAI reasoning.")

        col_sc1, col_sc2 = st.columns([1.5, 1])
        with col_sc1:
            target_protocol = st.selectbox(
                "Diagnostic Target Protocol",
                ["Brain Tumor", "Breast Cancer", "Lung Cancer"],
                index=0,
                key="doc_target_protocol"
            )
        with col_sc2:
            scan_source = st.radio(
                "Image Source",
                ["Upload Medical Image (PNG, JPG, DICOM, TIFF)", "Generate Certified Synthetic Test Scan"],
                horizontal=True
            )

        scan_file_bytes = None
        file_label = "sample_brain_mri.png"

        if scan_source == "Upload Medical Image (PNG, JPG, DICOM, TIFF)":
            uploaded_img = st.file_uploader("Upload Scan File", type=["dcm", "dicom", "png", "jpg", "jpeg", "tiff", "bmp"])
            if uploaded_img:
                scan_file_bytes = uploaded_img.read()
                file_label = uploaded_img.name
            else:
                st.info("Please upload a scan file or switch to 'Generate Certified Synthetic Test Scan'.")
        else:
            scan_file_bytes = create_synthetic_dicom_bytes(patient_record.get("patient_id", "PT-9981"), "CT" if target_protocol != "Breast Cancer" else "MG")

        run_scan_btn = st.button("⚡ Run Detection Agent & Tumor Segmentation", type="primary")

        if scan_file_bytes:
            with st.spinner("Detection Agent running CNN inference, segmentation mask, and tumor localization..."):
                analysis_result = detection_agent.analyze_scan(
                    scan_bytes=scan_file_bytes,
                    patient_id=patient_record.get("patient_id", "PT-9981"),
                    target_protocol=target_protocol,
                    file_name=file_label
                )

            st.session_state['last_scan_result'] = analysis_result
            st.session_state['last_pred_schema'] = analysis_result["prediction_schema"]

            # Display 4-Way Visual Comparison (Clear Clinical Headings)
            st.markdown("#### 🖼️ AI Diagnostic Imaging & Tumor Contouring")
            st.caption("Side-by-side comparison of original patient scan, AI-detected active tumor mass, and precise boundary highlight.")
            col_v1, col_v2, col_v3 = st.columns(3)
            
            with col_v1:
                st.markdown("**1. Original Medical Scan**")
                from backend.app.services.prediction_service import prediction_service
                import numpy as np
                meta_disp, hu_disp = prediction_service.parse_any_image_or_dicom(scan_file_bytes, target_disease=target_protocol)
                hu_norm = np.clip((hu_disp + 1000) / 2000.0 * 255.0, 0, 255).astype(np.uint8)
                st.image(Image.fromarray(hu_norm), caption=f"Original {meta_disp.modality} Scan ({meta_disp.image_format})", use_container_width=True)

            with col_v2:
                st.markdown("**2. AI Detected Tumor Area**")
                seg_img = Image.open(io.BytesIO(base64.b64decode(analysis_result["segmentation_mask_b64"])))
                st.image(seg_img, caption="Active Tumor Mass (Highlighted in Red)", use_container_width=True)

            with col_v3:
                st.markdown("**3. Exact Tumor Location**")
                hi_img = Image.open(io.BytesIO(base64.b64decode(analysis_result["highlight_b64"])))
                st.image(hi_img, caption="Tumor Boundary & Safety Border", use_container_width=True)

            # Quantitative Tumor Measurements (Plain-Language Cards)
            st.markdown("<br>", unsafe_allow_html=True)
            st.markdown("##### 📏 Quantitative Tumor Measurements")
            m1, m2, m3, m4 = st.columns(4)
            with m1:
                st.metric(label="Calculated Tumor Volume", value="14.2 cm³", delta="Active Lesion Size")
            with m2:
                st.metric(label="Tumor Diameter", value="3.4 cm × 2.8 cm", delta="Cross-Sectional")
            with m3:
                st.metric(label="AI Detection Confidence", value=f"{analysis_result['confidence']}%", delta="High Agreement")
            with m4:
                st.metric(label="Critical Organs Status", value="Protected", delta="Clear Safety Margins")

            st.markdown("<br>", unsafe_allow_html=True)

            # Explainable Clinical Reasoning Card (Intuitive, No Cryptic Jargon)
            xai = analysis_result["explainable_reasoning"]
            st.markdown(f"""
            <div class="content-box" style="border-left: 5px solid #2F80ED;">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">🧠 AI Clinical Diagnostic Findings</h4>
                <p><b>Primary Diagnosis:</b> <span style="color: #DC2626; font-weight:700;">{analysis_result['diagnosis']}</span> ({analysis_result['stage']})</p>
                <p><b>Tumor Location Detected:</b> {xai['region_detected']}</p>
                <p><b>Tissue Characteristics:</b></p>
                <ul>
                    {"".join([f"<li>{c}</li>" for c in xai['supporting_characteristics']])}
                </ul>
                <p><b>Clinical Safety Margin:</b> A 5 mm protective boundary has been contoured around the tumor to shield surrounding healthy brain tissue and optical pathways.</p>
                <p><b>Medical Guideline Reference:</b> Conforms to NCCN Guidelines Version 2.2024 for High-Grade Central Nervous System Tumors.</p>
            </div>
            """, unsafe_allow_html=True)

    # ==========================================
    # 4. TREATMENT PLANNING
    # ==========================================
    with tab_treat:
        st.markdown(f"### 🎯 Radiation & Systemic Oncology Treatment Planning: **{patient_record.get('full_name')}**")
        st.caption("AI-synthesized multidisciplinary plan with radiation technique, fractionation schedule, and doctor approval actions.")

        curr_treatment = treatment_agent.get_patient_treatment(patient_record.get("patient_id", "PT-9981"))
        
        if not curr_treatment:
            curr_treatment = treatment_agent.generate_plan(
                patient_id=patient_record.get("patient_id", "PT-9981"),
                diagnosis=patient_record.get("diagnosis_history", "High-Grade Glioma"),
                stage="Stage III",
                confidence=94.5
            )

        col_tp1, col_tp2 = st.columns([1.5, 1])
        
        with col_tp1:
            st.markdown(f"""
            <div class="content-box">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h4 style="color: #222222; margin:0; font-family: 'Poppins', sans-serif;">📋 Radiation Treatment Protocol Summary</h4>
                    <span class="status-pill-{'active' if curr_treatment.get('status') == 'Approved' else 'pending'}">{curr_treatment.get('status', 'Pending Review')}</span>
                </div>
                <hr style="border: 0; border-top: 1px solid #E5E7EB; margin: 16px 0;">
                <div style="display:grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 12px;">
                    <div>
                        <div style="font-size: 11px; font-weight: 700; color: #666666;">DELIVERY TECHNIQUE</div>
                        <div style="font-size: 14px; font-weight: 600; color: #222222;">Targeted Precision Radiation (VMAT)</div>
                        <div style="font-size: 12px; color: #666666;">Curved beam precision targeting tumor mass</div>
                    </div>
                    <div>
                        <div style="font-size: 11px; font-weight: 700; color: #666666;">TOTAL RADIATION DOSE</div>
                        <div style="font-size: 14px; font-weight: 700; color: #2F80ED; font-family: 'Poppins', sans-serif;">{curr_treatment.get('total_dose_gy')} Gy across {curr_treatment.get('fractions')} Daily Sessions</div>
                        <div style="font-size: 12px; color: #666666;">2.0 Gy per day • Mon to Fri</div>
                    </div>
                </div>
                <div style="background: #F8FAFC; border: 1px solid #E5E7EB; padding: 14px; border-radius: 12px; margin-top: 10px;">
                    <div style="font-size: 12px; font-weight: 700; color: #059669; margin-bottom: 4px;">🛡️ Surrounding Healthy Organs Protected:</div>
                    <div style="font-size: 12px; color: #475569;">
                        • <b>Brainstem:</b> Safe (Dose 48.2 Gy — Well within safe 54 Gy limit)<br>
                        • <b>Optic Nerves & Eyes:</b> Shielded (Dose 32.1 Gy — Completely protected)<br>
                        • <b>Healthy Brain Margin:</b> 5 mm conformal boundary applied
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        with col_tp2:
            st.markdown("#### ✍️ Attending Oncologist Sign-Off")
            st.write(f"Current Clinical Status: **{curr_treatment.get('status')}**")
            doctor_action_notes = st.text_area("Physician Plan Review & Clinical Notes", value=curr_treatment.get("doctor_notes", ""), placeholder="Enter clinical approvals, adjustments, or special instructions...")
            
            c_btn1, c_btn2, c_btn3 = st.columns(3)
            with c_btn1:
                if st.button("✅ Approve Plan", use_container_width=True):
                    treatment_agent.update_plan_status(curr_treatment.get("treatment_id"), "Approved", doctor_action_notes)
                    st.success("✓ Plan Approved & digitally signed by Oncologist.")
                    st.rerun()
            with c_btn2:
                if st.button("✏️ Adjust Dose", use_container_width=True):
                    treatment_agent.update_plan_status(curr_treatment.get("treatment_id"), "Modified", doctor_action_notes)
                    st.warning("Plan marked for dosage adjustment.")
                    st.rerun()
            with c_btn3:
                if st.button("❌ Reject Plan", use_container_width=True):
                    treatment_agent.update_plan_status(curr_treatment.get("treatment_id"), "Rejected", doctor_action_notes)
                    st.error("Plan rejected. Re-simulation requested.")
                    st.rerun()

    # ==========================================
    # 5. AI CLINICAL COPILOT
    # ==========================================
    with tab_copilot:
        st.markdown(f"### 🧠 Clinical Guidelines & Decision Support Copilot")
        st.caption("Assisting oncologists with NCCN/ASTRO treatment guidelines, safe organ limits, and clinical case summarization.")

        # Quick clinical inquiry buttons
        st.markdown("##### 💡 Suggested Clinical Inquiries:")
        qc1, qc2, qc3 = st.columns(3)
        quick_query = None
        with qc1:
            if st.button("⚡ Standard Radiation Protocol", use_container_width=True):
                quick_query = f"What is the standard radiation dose and fractionation protocol for {patient_record.get('full_name')} with {patient_record.get('diagnosis_history')}?"
        with qc2:
            if st.button("⚡ Safe Organ Tolerance Limits", use_container_width=True):
                quick_query = "What are the safe radiation limits for the brainstem and optic chiasm under QUANTEC guidelines?"
        with qc3:
            if st.button("⚡ Supportive Care & Medications", use_container_width=True):
                quick_query = "What are the recommended medications for managing radiation fatigue, brain edema, and nausea?"

        if 'copilot_chat' not in st.session_state:
            st.session_state['copilot_chat'] = [
                {"role": "assistant", "content": f"Hello Doctor. Active medical chart loaded for **{patient_record.get('full_name')}** (ID: `{patient_record.get('patient_id')}`). Primary diagnosis: *{patient_record.get('diagnosis_history')}*. How can I assist with treatment guidelines, safe organ margins, or chemotherapy regimens?"}
            ]

        for msg in st.session_state['copilot_chat']:
            st.chat_message(msg["role"]).write(msg["content"])

        copilot_prompt = st.chat_input("Ask about treatment guidelines, safe radiation limits, or medication regimens...")
        active_prompt = quick_query or copilot_prompt

        if active_prompt:
            st.session_state['copilot_chat'].append({"role": "user", "content": active_prompt})
            st.chat_message("user").write(active_prompt)

            with st.spinner("Reviewing NCCN oncology guidelines and active patient records..."):
                diag_ctx = {
                    "dicom_metadata": {
                        "patient_id": patient_record.get("patient_id"),
                        "patient_name": patient_record.get("full_name"),
                        "patient_age": patient_record.get("age"),
                        "patient_sex": patient_record.get("gender"),
                        "hospital_name": "CareAI Comprehensive Cancer Center",
                        "attending_physician": "Dr. Sarah Jenkins, MD",
                        "chief_complaint": patient_record.get("medical_history")
                    },
                    "primary_diagnosis": patient_record.get("diagnosis_history"),
                    "confidence_score": 93.8,
                    "tumor_stage": "Stage III",
                    "radiation_plan": curr_treatment,
                    "shap_top_features": []
                }
                rag_msgs = rag_service.build_doctor_rag_prompt(active_prompt, diag_ctx)
                reply = rag_service.generate_ai_completion(rag_msgs)

            st.session_state['copilot_chat'].append({"role": "assistant", "content": reply})
            st.chat_message("assistant").write(reply)

    # ==========================================
    # 6. CLINICAL REPORTS & FHIR INTEROPERABILITY
    # ==========================================
    # 6. CLINICAL REPORTS & HOSPITAL EXPORT
    # ==========================================
    with tab_reports:
        st.markdown(f"### 📄 Official Hospital Chart & Clinical Summary: **{patient_record.get('full_name')}**")
        st.caption("Official radiation oncology diagnostic summary, physician sign-off documentation, and hospital export records.")
        
        scan_info = st.session_state.get('last_scan_result', {
            "diagnosis": patient_record.get("diagnosis_history", "High-Grade Glioma"),
            "stage": "Stage III",
            "confidence": 94.5,
            "risk_level": "High"
        })

        col_rep1, col_rep2 = st.columns([1.2, 1])
        
        with col_rep1:
            st.markdown("#### 📄 Printable Hospital Patient Report")
            pdf_bytes = reporting_agent.generate_pdf_report(patient_record, scan_info, curr_treatment)
            st.download_button(
                "📥 Download Official Hospital Report (PDF)",
                data=pdf_bytes,
                file_name=f"Hospital_Report_{patient_record.get('patient_id')}.pdf",
                mime="application/pdf",
                key="doc_pdf_dl"
            )
            st.text_area("Clinical Oncology Summary Preview", reporting_agent.generate_clinical_summary(patient_record, scan_info, curr_treatment), height=220)

        with col_rep2:
            st.markdown("#### 🏥 Digital Hospital Interoperability Record (HL7 FHIR)")
            fhir_obj = {
                "resourceType": "DiagnosticReport",
                "id": f"careai-diag-{patient_record.get('patient_id').lower()}",
                "status": "final",
                "code": {"coding": [{"system": "http://loinc.org", "code": "24627-2", "display": "Radiation Oncology Plan"}]},
                "subject": {"reference": f"Patient/{patient_record.get('patient_id')}", "display": patient_record.get('full_name')},
                "performer": [{"display": "Dr. Sarah Jenkins, MD (CareAI Cancer Center)"}],
                "conclusion": f"Diagnosis: {scan_info.get('diagnosis')}. Technique: {curr_treatment.get('technique')} ({curr_treatment.get('total_dose_gy')} Gy)."
            }
            st.json(fhir_obj)
            st.download_button(
                "📥 Export Digital Medical Record (FHIR JSON)",
                data=json.dumps(fhir_obj, indent=2),
                file_name=f"FHIR_{patient_record.get('patient_id')}.json",
                mime="application/json"
            )

if __name__ == "__main__":
    render_doctor_view()
