import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

import streamlit as st
import io
import datetime
from backend.app.db.database import get_connection
from backend.app.agents.intake_agent import intake_agent
from backend.app.agents.treatment_agent import treatment_agent
from backend.app.agents.patient_care_agent import patient_care_agent
from backend.app.services.rag_service import rag_service

def render_patient_view():
    st.markdown("""
        <style>
        .patient-top {
            background: linear-gradient(135deg, #1B5FCC 0%, #2F80ED 100%);
            color: white;
            padding: 20px 24px;
            border-radius: 16px;
            margin-bottom: 24px;
            box-shadow: 0 8px 20px rgba(47, 128, 237, 0.15);
        }
        .patient-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 22px;
            box-shadow: 0 4px 14px rgba(0,0,0,0.03);
            margin-bottom: 18px;
        }
        .journey-step-done {
            background: #F0FDF4;
            border: 1px solid #DCFCE7;
            border-left: 4px solid #10B981;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 10px;
            font-size: 13.5px;
            color: #1F2937;
        }
        .journey-step-active {
            background: #EFF6FF;
            border: 1px solid #DBEAFE;
            border-left: 4px solid #2F80ED;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 10px;
            font-size: 13.5px;
            font-weight: 600;
            color: #1B5FCC;
        }
        .journey-step-pending {
            background: #F8FAFC;
            border: 1px solid #F1F5F9;
            border-left: 4px solid #CBD5E1;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 10px;
            font-size: 13.5px;
            color: #666666;
        }
        .care-task {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            padding: 12px 16px;
            border-radius: 10px;
            margin-bottom: 10px;
            box-shadow: 0 2px 6px rgba(0,0,0,0.02);
            transition: all 0.2s ease;
        }
        .care-task:hover {
            border-color: #60A5FA;
        }
        .alert-banner-danger {
            background: #FEF2F2;
            border: 1px solid #FECACA;
            color: #991B1B;
            padding: 14px 18px;
            border-radius: 12px;
            margin-bottom: 16px;
        }
        </style>
    """, unsafe_allow_html=True)

    active_pid = st.session_state.get('active_patient_id', 'PT-9981')
    patient = intake_agent.get_patient(active_pid)
    treatment = treatment_agent.get_patient_treatment(active_pid)

    patient_name = patient.get('full_name', 'Patient')
    first_name = patient_name.split(" ")[0]

    # Warm Welcome Header
    st.markdown(f"""
    <div class="patient-top">
        <h2 style="margin:0; font-size:22px; color:white; font-family:'Poppins',sans-serif;">👋 Welcome back, {first_name}</h2>
        <p style="margin:4px 0 0 0; font-size:13.5px; color:#DBEAFE;">Your personalized oncology recovery & daily care companion.</p>
    </div>
    """, unsafe_allow_html=True)

    # Patient Portal Navigation Tabs
    p_tab_home, p_tab_diag, p_tab_journey, p_tab_plan, p_tab_sym, p_tab_apts, p_tab_bot = st.tabs([
        "🏠 Home Dashboard",
        "📋 My Diagnosis",
        "🗺️ Treatment Journey",
        "🌿 Daily Care Plan",
        "🩺 Symptom Monitoring",
        "📅 Appointments",
        "💬 AI Care Companion"
    ])

    # ==========================================
    # 1. HOME DASHBOARD
    # ==========================================
    with p_tab_home:
        col_h1, col_h2 = st.columns([1.5, 1])
        
        with col_h1:
            st.markdown(f"""
            <div class="patient-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <h3 style="color: #222222; margin:0; font-family: 'Poppins', sans-serif;">Your Health & Care Overview</h3>
                    <span style="background: #EFF6FF; color: #1B5FCC; font-size: 12px; font-weight: 600; padding: 4px 14px; border-radius: 14px; border: 1px solid #DBEAFE;">Treatment on Schedule</span>
                </div>
                <hr style="border: 0; border-top: 1px solid #E5E7EB; margin: 16px 0;">
                <p><b>Diagnosis:</b> {patient.get('diagnosis_history', 'High-Grade Glioma')}</p>
                <p><b>Your Attending Oncologist:</b> Dr. Sarah Jenkins, MD</p>
                <p><b>Treatment Center:</b> CareAI Comprehensive Cancer Center & Hospital</p>
                <hr style="border: 0; border-top: 1px solid #E5E7EB; margin: 16px 0;">
                <p><b>Overall Treatment Progress (Session 14 of 30 Completed):</b></p>
            </div>
            """, unsafe_allow_html=True)
            st.progress(0.47)
            st.caption("🌟 Halfway there! You are making steady progress every single day.")

            # Daily Hydration & Comfort Routine
            st.markdown("#### 💧 Today's Hydration & Wellness Goal")
            if 'water_glasses' not in st.session_state:
                st.session_state['water_glasses'] = 5

            w_col1, w_col2, w_col3 = st.columns([2, 1, 1])
            with w_col1:
                st.progress(min(1.0, st.session_state['water_glasses'] / 8.0))
                st.caption(f"**{st.session_state['water_glasses']} of 8 glasses logged today** (Hydration flushes cellular waste and keeps energy steady).")
            with w_col2:
                if st.button("➕ Drink 1 Glass", use_container_width=True):
                    if st.session_state['water_glasses'] < 8:
                        st.session_state['water_glasses'] += 1
                        st.rerun()
            with w_col3:
                if st.button("🔄 Reset", use_container_width=True):
                    st.session_state['water_glasses'] = 0
                    st.rerun()

        with col_h2:
            st.markdown(f"""
            <div class="patient-card" style="border-top: 4px solid #2F80ED;">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Next Radiation Visit</h4>
                <h2 style="color: #2F80ED; margin: 4px 0; font-family: 'Poppins', sans-serif;">Tomorrow, 10:30 AM</h2>
                <p style="color: #666666; font-size: 13px;">Daily Gentle Beam Session 15 • Linear Accelerator Room 3</p>
                <p style="font-size: 12px; color: #059669;"><b>✓ Comfort Tip:</b> Wear comfortable, loose cotton clothing and drink water beforehand.</p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("""
            <div class="patient-card">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Today's Comfort Checklist</h4>
                <p style="font-size: 13px; color: #666666; margin-bottom: 6px;">Check off your gentle daily habits:</p>
            </div>
            """, unsafe_allow_html=True)
            st.checkbox("💊 Morning prescribed medicine taken with breakfast", value=True)
            st.checkbox("💧 Midday hydration glass", value=True)
            st.checkbox("🛌 20-minute restful afternoon nap", value=False)
            st.checkbox("🧴 Gentle skin lotion applied (after appointment)", value=True)

    # ==========================================
    # 2. MY DIAGNOSIS (SIMPLE LANGUAGE)
    # ==========================================
    with p_tab_diag:
        st.markdown("### 📋 Understanding Your Diagnosis in Simple Terms")
        st.markdown("""
        Medical terms can often sound intimidating. Here is a clear, simple explanation prepared by your care team.
        """)

        diag = patient.get('diagnosis_history', 'High-Grade Glioma')

        col_d1, col_d2 = st.columns([1.2, 1])
        with col_d1:
            st.markdown(f"""
            <div class="patient-card">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">What Was Found</h4>
                <p><b>Condition:</b> {diag}</p>
                <p><b>What It Means:</b> An area of abnormal cells was identified in the scan. Your surgical team already removed the main mass, and your follow-up radiation therapy is designed to gently eliminate any microscopic cells that might remain.</p>
                <hr style="border: 0; border-top: 1px solid #E5E7EB; margin: 16px 0;">
                <h4 style="color: #222222; font-family: 'Poppins', sans-serif;">Common Symptoms You May Experience</h4>
                <ul>
                    <li>Mild, temporary morning headaches or pressure.</li>
                    <li>Feeling more tired than usual in the afternoon (radiation fatigue).</li>
                    <li>Mild skin tenderness or warmth in the treated area.</li>
                </ul>
            </div>
            """, unsafe_allow_html=True)

        with col_d2:
            st.markdown("""
            <div class="patient-card" style="background: #FFFFFF; border: 1px solid #E5E7EB;">
                <h4 style="color: #222222; margin-top:0; font-family: 'Poppins', sans-serif;">Recommended Next Steps</h4>
                <p>1. <b>Follow Your Daily Care Routine:</b> Take your prescribed medicines on time and rest when your body asks for it.</p>
                <p>2. <b>Stay Well Hydrated:</b> Drink 8 to 10 glasses of water daily to flush away cellular waste.</p>
                <p>3. <b>Log Any Symptoms:</b> Use the symptom tracker in this app so your doctor knows right away if anything feels uncomfortable.</p>
                <p>4. <b>You Are Not Alone:</b> Our team is here with you at every single step.</p>
            </div>
            """, unsafe_allow_html=True)

    # ==========================================
    # 3. TREATMENT JOURNEY
    # ==========================================
    with p_tab_journey:
        st.markdown("### 🗺️ Your Treatment Journey Roadmap")
        st.caption("Track each milestone as you progress toward recovery.")

        st.markdown("""
        <div class="patient-card">
            <div class="journey-step-done">✅ <b>1. Registration & Intake:</b> Your personal details and medical history were safely recorded.</div>
            <div class="journey-step-done">✅ <b>2. Scan Analysis:</b> High-resolution imaging mapped your anatomical area.</div>
            <div class="journey-step-done">✅ <b>3. Doctor Review:</b> Your radiation oncologist and tumor board reviewed your case.</div>
            <div class="journey-step-done">✅ <b>4. Treatment Ready:</b> Your personalized treatment plan was finalized.</div>
            <div class="journey-step-active">🔄 <b>5. Treatment In Progress:</b> You are actively attending your daily gentle 15-minute therapy sessions.</div>
            <div class="journey-step-pending">⬜ <b>6. Recovery Phase:</b> Healing phase with supportive care and symptom relief.</div>
            <div class="journey-step-pending">⬜ <b>7. Follow-Up:</b> Milestone consultation and routine wellness check-ins.</div>
        </div>
        """, unsafe_allow_html=True)

    # ==========================================
    # 4. DAILY CARE PLAN
    # ==========================================
    with p_tab_plan:
        st.markdown("### 🌿 Your Personalized Daily Care Schedule")
        st.caption("AI-generated daily routine customized to your recovery.")

        care_plan = patient_care_agent.generate_daily_care_plan(
            diagnosis=patient.get('diagnosis_history', 'High-Grade Glioma'),
            patient_name=patient_name
        )

        col_cp1, col_cp2, col_cp3 = st.columns(3)
        
        with col_cp1:
            st.markdown("#### 🌅 Morning Routine")
            for task in care_plan.get("morning", []):
                st.markdown(f"""
                <div class="care-task">
                    <span style="font-size:11px; font-weight:700; color:#2F80ED;">{task['time']} • {task['category']}</span>
                    <p style="margin: 3px 0 0 0; font-size:13px;">{task['task']}</p>
                </div>
                """, unsafe_allow_html=True)

        with col_cp2:
            st.markdown("#### ☀️ Afternoon Routine")
            for task in care_plan.get("afternoon", []):
                st.markdown(f"""
                <div class="care-task">
                    <span style="font-size:11px; font-weight:700; color:#27AE60;">{task['time']} • {task['category']}</span>
                    <p style="margin: 3px 0 0 0; font-size:13px;">{task['task']}</p>
                </div>
                """, unsafe_allow_html=True)

        with col_cp3:
            st.markdown("#### 🌙 Evening Routine")
            for task in care_plan.get("evening", []):
                st.markdown(f"""
                <div class="care-task">
                    <span style="font-size:11px; font-weight:700; color:#7C3AED;">{task['time']} • {task['category']}</span>
                    <p style="margin: 3px 0 0 0; font-size:13px;">{task['task']}</p>
                </div>
                """, unsafe_allow_html=True)

    # ==========================================
    # 5. SYMPTOM MONITORING
    # ==========================================
    with p_tab_sym:
        st.markdown("### 🩺 Daily Symptom Tracker & Doctor Alerts")
        st.caption("Tell us how you are feeling today. If any symptom is severe, an automated alert is immediately sent to your oncologist.")

        with st.form("symptom_logger_form"):
            col_sym1, col_sym2 = st.columns(2)
            with col_sym1:
                selected_sym = st.selectbox(
                    "Select Primary Symptom",
                    ["Headache", "Fatigue", "Nausea", "Dizziness", "Pain", "Skin Irritation", "Other"]
                )
                severity_val = st.slider("Severity Level (1 = Very Mild, 10 = Severe / Emergency)", 1, 10, 3)
            with col_sym2:
                sym_notes = st.text_area("How are you feeling? Any specific triggers or details?", value="Feeling a bit fatigued after my session today.")
            
            submit_sym = st.form_submit_button("📤 Submit Symptom Check-In")

        if submit_sym:
            eval_res = patient_care_agent.evaluate_symptom(
                patient_id=active_pid,
                symptom_name=selected_sym,
                severity=severity_val,
                notes=sym_notes
            )
            if eval_res["alert_doctor"]:
                st.markdown(f"""
                <div class="alert-banner-danger">
                    🚨 <b>High Severity Alert Sent to Doctor:</b> {eval_res['recommendation']}
                </div>
                """, unsafe_allow_html=True)
            else:
                st.success(f"✓ Check-in saved. {eval_res['recommendation']}")

        st.markdown("#### 📋 Your Recent Symptom History")
        past_syms = patient_care_agent.get_patient_symptoms(active_pid)
        if past_syms:
            for s in past_syms:
                alert_badge = "🚨 DOCTOR ALERTED" if s.get('alert_doctor') else "✓ NORMAL"
                st.info(f"**{s.get('symptom_name')}** (Severity: {s.get('severity_scale')}/10) — *{s.get('log_date')[:16]}* | {s.get('ai_recommendation')} [{alert_badge}]")
        else:
            st.write("No symptoms logged yet.")

    # ==========================================
    # 6. APPOINTMENTS
    # ==========================================
    with p_tab_apts:
        st.markdown("### 📅 Your Appointments & Radiation Schedule")
        
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM appointments WHERE patient_id = ? ORDER BY appointment_date ASC", (active_pid,))
        pt_apts = cursor.fetchall()
        conn.close()

        if pt_apts:
            for apt in pt_apts:
                st.markdown(f"""
                <div class="patient-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <h4 style="color:#222222; margin:0; font-family:'Poppins',sans-serif;">{apt['appointment_type']}</h4>
                        <span style="background:#EFF6FF; color:#1B5FCC; font-size:12px; font-weight:600; padding:3px 12px; border-radius:14px; border:1px solid #DBEAFE;">{apt['status']}</span>
                    </div>
                    <p style="margin:8px 0 0 0;">📅 <b>Date:</b> {apt['appointment_date']} at <b>{apt['appointment_time']}</b></p>
                    <p style="color:#666666; font-size:13px; margin:3px 0 0 0;">Notes: {apt['notes']}</p>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.write("No appointments currently scheduled.")

    # ==========================================
    # 7. AI CARE COMPANION (NON-TECHNICAL & REASSURING)
    # ==========================================
    with p_tab_bot:
        st.markdown("### 💬 Your 24/7 AI Oncology Care Companion")
        st.caption("Ask anything about your diagnosis, medicines, daily care, or emotional support. (This companion does not replace your doctor).")

        # Quick question helper chips (Common questions patients ask)
        col_q1, col_q2, col_q3, col_q4 = st.columns(4)
        with col_q1:
            if st.button("❓ Will radiation hurt?"):
                st.session_state['patient_quick_q'] = "Will my radiation therapy sessions hurt or make me radioactive?"
        with col_q2:
            if st.button("❓ Can I hug my family?"):
                st.session_state['patient_quick_q'] = "Is it safe to hug my children and pets immediately after my radiation appointments?"
        with col_q3:
            if st.button("❓ What foods help energy?"):
                st.session_state['patient_quick_q'] = "What nutritious foods and hydration tips should I follow to avoid feeling tired?"
        with col_q4:
            if st.button("❓ How to care for my skin?"):
                st.session_state['patient_quick_q'] = "How should I gently wash and moisturize my skin in the treated area?"

        if 'patient_companion_chat' not in st.session_state:
            st.session_state['patient_companion_chat'] = [
                {"role": "assistant", "content": f"Hello {first_name}! I am your CareAI Oncology Nurse Assistant. I am here to answer all your questions about your treatment, daily comfort, nutrition, and appointments in plain, reassuring words. What is on your mind today?"}
            ]

        for m in st.session_state['patient_companion_chat']:
            st.chat_message(m["role"]).write(m["content"])

        p_prompt = st.chat_input("Ask a question about your daily comfort, feelings, or appointments...")
        if 'patient_quick_q' in st.session_state:
            p_prompt = st.session_state.pop('patient_quick_q')

        if p_prompt:
            st.session_state['patient_companion_chat'].append({"role": "user", "content": p_prompt})
            st.chat_message("user").write(p_prompt)

            with st.spinner("Care Companion reviewing your care notes..."):
                diag_summary = {
                    "dicom_metadata": {"patient_name": patient_name, "modality": "Scan"},
                    "primary_diagnosis": patient.get("diagnosis_history", "High-Grade Glioma"),
                    "tumor_stage": "Active Recovery",
                    "radiation_plan": {"technique": "Targeted Precision Radiation", "fractions": 30, "total_dose_gy": 60.0}
                }
                rag_msgs = rag_service.build_patient_rag_prompt(p_prompt, diag_summary)
                bot_ans = rag_service.generate_ai_completion(rag_msgs)

            st.session_state['patient_companion_chat'].append({"role": "assistant", "content": bot_ans})
            st.chat_message("assistant").write(bot_ans)

if __name__ == "__main__":
    render_patient_view()
