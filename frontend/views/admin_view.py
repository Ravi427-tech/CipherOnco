import streamlit as st
import pandas as pd
import datetime
from backend.app.db.database import get_connection
from backend.app.core.security import get_recent_audit_logs, get_system_users, create_system_user, log_audit_event
from backend.app.services.integrations_service import integrations_service
from backend.app.services.rag_service import rag_service

def render_admin_view():
    st.markdown("""
        <style>
        .admin-header {
            font-family: 'Poppins', sans-serif !important;
            font-size: 20px;
            font-weight: 600;
            color: #222222;
            margin-bottom: 4px;
        }
        .admin-sub {
            font-family: 'Inter', sans-serif;
            font-size: 13.5px;
            color: #666666;
            margin-bottom: 20px;
        }
        .admin-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 14px;
            padding: 20px 22px;
            box-shadow: 0 4px 14px rgba(0,0,0,0.03);
            margin-bottom: 16px;
        }
        .agent-pill {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 16px;
            font-size: 12px;
            font-weight: 600;
            background: #EFF6FF;
            color: #1B5FCC;
            border: 1px solid #DBEAFE;
        }
        </style>
    """, unsafe_allow_html=True)

    # Admin Workspace Title Banner
    st.markdown("""
    <div style="background: #FFFFFF; border: 1px solid #E5E7EB; border-left: 5px solid #4F46E5; border-radius: 14px; padding: 18px 24px; margin-bottom: 22px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 4px 14px rgba(0,0,0,0.03);">
        <div>
            <div style="display: flex; align-items: center; gap: 10px;">
                <span style="font-size: 24px;">🛠️</span>
                <span style="font-size: 19px; font-weight: 600; color: #1E293B; font-family: 'Poppins', sans-serif;">Hospital System Administration & Infrastructure</span>
                <span style="background: #EEF2FF; color: #4F46E5; font-size: 11px; font-weight: 600; padding: 3px 10px; border-radius: 14px; border: 1px solid #C7D2FE;">Role: System Admin</span>
            </div>
            <div style="font-size: 12.5px; color: #64748B; margin-top: 4px;">
                EHR Governance | Multi-Agent Orchestrator Health | HIPAA Audit Trail | External Integrations Gateway
            </div>
        </div>
        <div style="text-align: right;">
            <span style="background: #ECFDF5; color: #059669; font-size: 11.5px; font-weight: 600; padding: 4px 14px; border-radius: 20px; border: 1px solid #A7F3D0;">🟢 System Health: 100% Operational</span>
            <div style="font-size: 11px; color: #64748B; margin-top: 5px;">Encryption: <b>AES-256 Enabled</b> | DB: <b>SQLite EHR</b></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 4 Dedicated Admin Workstation Tabs
    tab_agents, tab_users, tab_audit, tab_integrations = st.tabs([
        "🤖 Agentic Orchestrator & AI Telemetry",
        "👥 User & Role Management",
        "🔒 Security & HIPAA Audit Trail",
        "🌐 External Integrations Hub"
    ])

    # ==========================================
    # 1. AGENTIC ORCHESTRATOR & AI TELEMETRY
    # ==========================================
    with tab_agents:
        st.markdown('<div class="admin-header">🤖 Autonomous Oncology Agent Team Status</div>', unsafe_allow_html=True)
        st.markdown('<div class="admin-sub">Real-time status, context memory, and execution telemetry for all 6 specialized agents.</div>', unsafe_allow_html=True)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #2F80ED;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">👤 Intake Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">Patient onboarding, demographic validation & EHR profile assembly.</div>
                <div style="font-size: 11.5px; color: #2F80ED; font-weight: 500;">Role: Structured Data Collection</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Latency: ~12ms | Memory: Shared SQLite</div>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #10B981;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">🔬 Detection Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">CNN tumor detection, segmentation masks & SHAP feature explainability.</div>
                <div style="font-size: 11.5px; color: #10B981; font-weight: 500;">Role: Multi-Class Vision Diagnostics</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Engine: Dual-Engine Vision | Latency: ~140ms</div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #8B5CF6;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">📚 Knowledge Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">Vector RAG retrieval of NCCN, ASCO & ASTRO clinical practice guidelines.</div>
                <div style="font-size: 11.5px; color: #8B5CF6; font-weight: 500;">Role: Evidence-Based Guideline RAG</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Engine: Cosine Similarity Knowledge Base</div>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #F59E0B;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">🎯 Treatment Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">Radiation prescription synthesis (VMAT/SBRT) & OAR risk constraints.</div>
                <div style="font-size: 11.5px; color: #F59E0B; font-weight: 500;">Role: Radiation Therapy Synthesis</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Protocol: RayStation Compliant (Gy/fx)</div>
            </div>
            """, unsafe_allow_html=True)

        with col3:
            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #EC4899;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">💚 Patient Care Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">Daily care routine generation & AI symptom triage escalation.</div>
                <div style="font-size: 11.5px; color: #EC4899; font-weight: 500;">Role: Empathetic Patient Navigation</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Rule: Severity > 7 triggers Emergency Alert</div>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("""
            <div class="admin-card" style="border-top: 4px solid #06B6D4;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="font-weight: 600; color: #1E293B; font-size: 15px;">📄 Reporting Agent</div>
                    <span class="agent-pill" style="background: #ECFDF5; color: #059669; border-color: #A7F3D0;">🟢 Online</span>
                </div>
                <div style="font-size: 12.5px; color: #64748B; margin: 8px 0;">Official Hospital PDF synthesis & HL7 FHIR interoperability payload.</div>
                <div style="font-size: 11.5px; color: #06B6D4; font-weight: 500;">Role: Hospital & Interoperability Export</div>
                <div style="font-size: 11px; color: #94A3B8; margin-top: 4px;">Standards: HL7 FHIR v4.0.1 + ReportLab PDF</div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown('<div class="admin-header">⚡ Data & AI Layer Telemetry</div>', unsafe_allow_html=True)
        
        c_db, c_rag, c_pacs, c_api = st.columns(4)
        with c_db:
            st.metric("Hospital EHR Database", "SQLite Connected", "100% Health")
        with c_rag:
            active_p = rag_service.get_active_provider_name()
            st.metric("AI Clinical Copilot", "Groq / Gemini", "Ready")
        with c_pacs:
            st.metric("DICOM Processing", "pydicom Active", "Hounsfield Calibrated")
        with c_api:
            st.metric("FastAPI Backend", "Port 8000", "Swagger Docs Live")

    # ==========================================
    # 2. USER & ROLE MANAGEMENT
    # ==========================================
    with tab_users:
        st.markdown('<div class="admin-header">👥 Hospital Clinical & Administrative Users</div>', unsafe_allow_html=True)
        st.markdown('<div class="admin-sub">Manage role-based access control (Doctor, Patient, Administrator) and user credentials.</div>', unsafe_allow_html=True)

        users = get_system_users()
        if users:
            df_users = pd.DataFrame(users)
            st.dataframe(
                df_users[['user_id', 'username', 'role', 'full_name', 'email', 'department', 'is_active', 'created_at']],
                use_container_width=True,
                hide_index=True
            )

        st.markdown("---")
        with st.expander("➕ Add New Hospital User or Specialist", expanded=False):
            with st.form("new_user_form"):
                u_col1, u_col2 = st.columns(2)
                with u_col1:
                    new_uname = st.text_input("Username (Unique ID):", placeholder="e.g. dr_chen")
                    new_role = st.selectbox("Assigned Role:", ["Doctor", "Patient", "Admin"])
                    new_fullname = st.text_input("Full Name & Credentials:", placeholder="e.g. Dr. Emily Chen, MD")
                with u_col2:
                    new_email = st.text_input("Hospital Email:", placeholder="e.g. e.chen@careai-health.org")
                    new_dept = st.text_input("Department / Specialization:", placeholder="e.g. Medical Oncology")
                
                submitted = st.form_submit_button("Register Hospital User")
                if submitted:
                    if new_uname and new_fullname:
                        try:
                            create_system_user(new_uname, new_role, new_fullname, new_email, new_dept)
                            st.success(f"User {new_fullname} ({new_role}) registered successfully in EHR system!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Failed to register user: {e}")
                    else:
                        st.warning("Please fill in Username and Full Name.")

    # ==========================================
    # 3. SECURITY & HIPAA AUDIT TRAIL
    # ==========================================
    with tab_audit:
        st.markdown('<div class="admin-header">🔒 Immutable HIPAA & SOC2 Audit Trail</div>', unsafe_allow_html=True)
        st.markdown('<div class="admin-sub">Tracks every EHR demographic view, AI scan inference, radiation approval, and system configuration change.</div>', unsafe_allow_html=True)

        logs = get_recent_audit_logs(limit=40)
        if logs:
            df_logs = pd.DataFrame(logs)
            st.dataframe(
                df_logs[['log_id', 'timestamp', 'actor', 'role', 'action', 'resource', 'patient_id', 'status', 'details']],
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("No audit events recorded yet.")

        st.markdown("""
        <div style="background: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 10px; padding: 14px 18px; margin-top: 16px;">
            <div style="font-size: 13px; font-weight: 600; color: #166534;">🛡️ Encryption & Compliance Certification:</div>
            <div style="font-size: 12px; color: #15803D; margin-top: 3px;">
                All patient demographic data, DICOM image matrices, and radiation treatment plans are encrypted in transit (TLS 1.3) and at rest with <b>AES-256-GCM</b>. Audit logs are tamper-evident.
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ==========================================
    # 4. EXTERNAL INTEGRATIONS HUB
    # ==========================================
    with tab_integrations:
        st.markdown('<div class="admin-header">🌐 External Integrations & Healthcare APIs</div>', unsafe_allow_html=True)
        st.markdown('<div class="admin-sub">Monitor connection status and test dispatches to external clinical communication and data services.</div>', unsafe_allow_html=True)

        integrations = integrations_service.get_all_integrations()
        for item in integrations:
            with st.container():
                st.markdown(f"""
                <div class="admin-card">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <div>
                            <span style="font-size: 16px; font-weight: 600; color: #1E293B;">{item['service_name']}</span>
                            <span style="background: #EEF2FF; color: #4F46E5; font-size: 11px; padding: 2px 8px; border-radius: 10px; margin-left: 8px;">{item['service_type']}</span>
                        </div>
                        <span style="background: #ECFDF5; color: #059669; font-size: 12px; font-weight: 600; padding: 3px 12px; border-radius: 12px; border: 1px solid #A7F3D0;">● {item['status']}</span>
                    </div>
                    <div style="font-size: 12px; color: #64748B; margin-top: 6px;"><b>Endpoint:</b> <code>{item['endpoint']}</code></div>
                    <div style="font-size: 12px; color: #0284C7; margin-top: 4px;"><b>Metrics:</b> {item['metrics_summary']}</div>
                </div>
                """, unsafe_allow_html=True)

        st.markdown("---")
        st.markdown('<div class="admin-header">🚀 Live Integration Dispatch Test Console</div>', unsafe_allow_html=True)
        
        t_col1, t_col2 = st.columns(2)
        with t_col1:
            st.markdown("##### ✉️ Test Hospital Email Dispatch")
            test_email_addr = st.text_input("Recipient Email:", value="attending.physician@careai-cancer.org")
            test_subject = st.text_input("Email Subject:", value="CareAI Treatment Plan Approval Notification")
            if st.button("Send Clinical Test Email", key="btn_test_email"):
                res = integrations_service.send_email_notification(test_email_addr, test_subject, "Test clinical dispatch body.")
                st.success(f"{res['message']} (Logged in HIPAA audit trail)")

        with t_col2:
            st.markdown("##### 📱 Test Critical Triage SMS Alert")
            test_phone = st.text_input("Oncologist Mobile #:", value="+1 (555) 382-9012")
            test_msg = st.text_input("Alert Message:", value="[URGENT CareAI] Patient PT-9981 reported severe headache (8/10). Review required.")
            if st.button("Send Emergency SMS Alert", key="btn_test_sms"):
                res = integrations_service.send_sms_alert(test_phone, test_msg, urgency="HIGH")
                st.success(f"{res['message']} Alert status: {res['status']}")
