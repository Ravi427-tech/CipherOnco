import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import streamlit as st
from backend.app.db.database import get_connection, init_db
from backend.app.core.config import settings

# Initialize Database if needed
init_db()

st.set_page_config(
    page_title="CareAI Oncology Platform | Hospital SaaS",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject PWA & Mobile App Meta Tags & Service Worker
st.markdown("""
    <head>
        <link rel="manifest" href="data:application/manifest+json;charset=utf-8;base64,ew0KICAibmFtZSI6ICJDYXJlQUkgT25jb2xvZ3kgUGxhdGZvcm0iLA0KICAic2hvcnRfbmFtZSI6ICJDYXJlQUkiLA0KICAiZGVzY3JpcHRpb24iOiAiQUktUG93ZXJlZCBDYW5jZXIgRGV0ZWN0aW9uLCBUcmVhdG1lbnQgUGxhbm5pbmcgJiBQYXRpZW50IENhcmUgTWFuYWdlbWVudCIsDQogICJzdGFydF91cmwiOiAiLyIsDQogICJkaXNwbGF5IjogInN0YW5kYWxvbmUiLA0KICAiYmFja2dyb3VuZF9jb2xvciI6ICIjRjhGQUZDIiwNCiAgInRoZW1lX2NvbG9yIjogIiMwRjRDODEiLA0KICAib3JpZW50YXRpb24iOiAiYW55IiwNCiAgImljb25zIjogWw0KICAgIHsNCiAgICAgICJzcmMiOiAiaHR0cHM6Ly9jZG4taWNvbnMtcG5nLmZsYXRpY29uLmNvbS81MTIvMjk2Ni8yOTY2MzI3LnBuZyIsDQogICAgICAic2l6ZXMiOiAiMTkyeDE5MiIsDQogICAgICAidHlwZSI6ICJpbWFnZS9wbmciLA0KICAgICAgInB1cnBvc2UiOiAiYW55IG1hc2thYmxlIg0KICAgIH0sDQogICAgew0KICAgICAgInNyYyI6ICJodHRwczovL2Nkbi1pY29ucy1wbmcuZmxhdGljb24uY29tLzUxMi8yOTY2LzI5NjYzMjcucG5nIiwNCiAgICAgICJzaXplcyI6ICI1MTJ4NTEyIiwNCiAgICAgICJ0eXBlIjogImltYWdlL3BuZyIsDQogICAgICAicHVycG9zZSI6ICJhbnkgbWFza2FibGUiDQogICAgfQ0KICBdLA0KICAiY2F0ZWdvcmllcyI6IFsNCiAgICAibWVkaWNhbCIsDQogICAgImhlYWx0aCIsDQogICAgInByb2R1Y3Rpdml0eSINCiAgXQ0KfQ==">
        <link rel="icon" type="image/png" href="https://cdn-icons-png.flaticon.com/512/2966/2966327.png">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <meta name="apple-mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
        <meta name="apple-mobile-web-app-title" content="CareAI Oncology">
        <meta name="mobile-web-app-capable" content="yes">
        <meta name="theme-color" content="#2F80ED">
        <script>
            if ('serviceWorker' in navigator) {
                window.addEventListener('load', function() {
                    navigator.serviceWorker.register('/app/static/sw.js').then(
                        function(reg) { console.log('CareAI PWA ServiceWorker active:', reg.scope); },
                        function(err) { console.log('CareAI ServiceWorker failed:', err); }
                    );
                });
            }
        </script>
    </head>
""", unsafe_allow_html=True)

# Modern Healthcare SaaS Blue-White CSS
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Poppins:wght@500;600;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #666666;
        background-color: #F8FAFC;
    }
    
    h1, h2, h3, h4, h5, h6, .brand-title, .portal-header {
        font-family: 'Poppins', sans-serif !important;
        font-weight: 600 !important;
        color: #222222 !important;
    }
    
    p, span, label, div {
        font-family: 'Inter', sans-serif;
    }
    
    .stApp {
        background-color: #F8FAFC;
    }
    
    /* Healthcare SaaS Hospital Topbar */
    .hospital-topbar {
        background: linear-gradient(135deg, #1B5FCC 0%, #2F80ED 100%);
        color: white;
        padding: 20px 28px;
        border-radius: 16px;
        margin-bottom: 24px;
        box-shadow: 0 10px 25px -5px rgba(47, 128, 237, 0.2), 0 4px 10px -2px rgba(47, 128, 237, 0.1);
        display: flex;
        align-items: center;
        justify-content: space-between;
    }
    .brand-title {
        font-size: 24px;
        letter-spacing: -0.3px;
        color: #FFFFFF !important;
        margin: 0;
    }
    .brand-tagline {
        font-size: 13px;
        color: #DBEAFE;
        margin: 2px 0 0 0;
    }
    .system-badge {
        background: rgba(255, 255, 255, 0.18);
        backdrop-filter: blur(8px);
        padding: 6px 16px;
        border-radius: 24px;
        font-size: 12px;
        font-weight: 500;
        color: #FFFFFF;
        border: 1px solid rgba(255, 255, 255, 0.3);
    }
    
    /* White Card Based Design */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 18px 20px;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.03);
        margin-bottom: 12px;
        transition: all 0.2s ease-in-out;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        border-color: #60A5FA;
        box-shadow: 0 10px 20px -3px rgba(47, 128, 237, 0.08);
    }
    .kpi-title {
        font-size: 12px;
        font-weight: 600;
        color: #666666;
        text-transform: uppercase;
        letter-spacing: 0.6px;
    }
    .kpi-value {
        font-size: 28px;
        font-family: 'Poppins', sans-serif !important;
        font-weight: 700 !important;
        color: #222222 !important;
        margin: 4px 0 0 0;
    }
    .kpi-sub {
        font-size: 12px;
        color: #2F80ED;
        font-weight: 500;
        margin-top: 4px;
    }
    
    /* Clean Content Containers */
    .content-box {
        background: #FFFFFF;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 24px;
        box-shadow: 0 4px 16px rgba(0, 0, 0, 0.03);
        margin-bottom: 20px;
    }
    
    /* Modern Buttons */
    .stButton>button {
        background: #2F80ED;
        color: #FFFFFF !important;
        border-radius: 10px;
        font-family: 'Poppins', sans-serif;
        font-weight: 500;
        border: 1px solid transparent;
        padding: 9px 20px;
        transition: all 0.2s ease-in-out;
        box-shadow: 0 4px 12px rgba(47, 128, 237, 0.2);
    }
    .stButton>button:hover {
        background: #1B5FCC;
        color: #FFFFFF !important;
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(27, 95, 204, 0.3);
    }
    
    /* Modern Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: transparent;
        border-bottom: 2px solid #E5E7EB;
        padding-bottom: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px 8px 0 0;
        padding: 10px 18px;
        font-family: 'Poppins', sans-serif;
        font-weight: 500;
        font-size: 13.5px;
        color: #666666;
        background-color: transparent;
        border: none;
        transition: all 0.2s;
    }
    .stTabs [aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #2F80ED !important;
        border-bottom: 3px solid #2F80ED !important;
        font-weight: 600 !important;
    }
    
    /* Badge Pills */
    .status-pill-active {
        background-color: #EFF6FF;
        color: #1B5FCC;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 12px;
        border: 1px solid #DBEAFE;
    }
    .status-pill-pending {
        background-color: #FFFBEB;
        color: #B45309;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 12px;
        border: 1px solid #FDE68A;
    }
    .status-pill-high {
        background-color: #FEF2F2;
        color: #DC2626;
        padding: 4px 12px;
        border-radius: 20px;
        font-weight: 600;
        font-size: 12px;
        border: 1px solid #FECACA;
    }
    
    /* Form Inputs */
    .stTextInput>div>div>input, .stTextArea>div>div>textarea, .stSelectbox>div>div {
        border-radius: 10px;
        border: 1px solid #E5E7EB;
        color: #222222;
        font-family: 'Inter', sans-serif;
    }
    .stTextInput>div>div>input:focus, .stTextArea>div>div>textarea:focus {
        border-color: #2F80ED;
        box-shadow: 0 0 0 2px rgba(47, 128, 237, 0.15);
    }
    </style>
""", unsafe_allow_html=True)

# Hospital Top Bar Banner (Epic / Cerner style)
st.markdown("""
<div class="hospital-topbar">
    <div>
        <div style="display: flex; align-items: center; gap: 12px;">
            <span style="font-size: 30px;">🏥</span>
            <div>
                <div class="brand-title">CareAI Comprehensive Cancer Center</div>
                <div class="brand-tagline">Clinical Oncology, Precision Radiation Therapy & Patient Navigation System</div>
            </div>
        </div>
    </div>
    <div style="text-align: right;">
        <span class="system-badge">🟢 Clinical System Online</span>
        <div style="font-size: 11px; color: #BAE6FD; margin-top: 5px;">
            Attending: <b>Dr. Sarah Jenkins, MD, FASTRO</b> | Dept. of Radiation Oncology
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# SIDEBAR: Hospital Navigation
st.sidebar.markdown("""
<div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
    <span style="font-size: 28px;">🏥</span>
    <div>
        <div style="font-size: 18px; font-weight: 600; color: #222222; font-family: 'Poppins', sans-serif;">CareAI Health</div>
        <div style="font-size: 11.5px; color: #666666;">Hospital Workstation v3.5</div>
    </div>
</div>
""", unsafe_allow_html=True)

st.sidebar.markdown("---")

# Role Switcher
role_selection = st.sidebar.radio(
    "Select Hospital Portal:",
    [
        "👨‍⚕️ Doctor Clinical Workstation",
        "💚 Patient Care Portal (MyChart)",
        "🛠️ Hospital System Administrator"
    ],
    index=0
)

st.sidebar.markdown("---")

# Patient Context Selector from SQLite EHR
conn = get_connection()
cursor = conn.cursor()
cursor.execute("SELECT patient_id, full_name, diagnosis_history, age, gender FROM patients ORDER BY created_at ASC")
patients_list = cursor.fetchall()
conn.close()

patient_options = {f"{p['full_name']} ({p['patient_id']} - {p['age']}y {p['gender']})": p['patient_id'] for p in patients_list}

if patient_options:
    selected_label = st.sidebar.selectbox(
        "👤 Active Patient Record:",
        list(patient_options.keys()),
        index=0,
        help="Select a patient to view their medical scans, treatment plan, and daily care record."
    )
    current_patient_id = patient_options[selected_label]
    st.session_state['active_patient_id'] = current_patient_id
else:
    st.session_state['active_patient_id'] = "PT-9981"

# Active Patient Summary Card in Sidebar
active_pid = st.session_state.get('active_patient_id', 'PT-9981')
conn = get_connection()
cursor = conn.cursor()
cursor.execute("SELECT * FROM patients WHERE patient_id = ?", (active_pid,))
pt_record = cursor.fetchone()
conn.close()

if pt_record:
    st.sidebar.markdown(f"""
    <div style="background: #FFFFFF; border: 1px solid #E5E7EB; border-left: 4px solid #2F80ED; padding: 14px 16px; border-radius: 12px; margin-top: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.03);">
        <div style="font-size: 11px; font-weight: 600; color: #2F80ED; letter-spacing: 0.5px; text-transform: uppercase;">Selected Patient Profile</div>
        <div style="font-size: 16px; font-weight: 600; color: #222222; font-family: 'Poppins', sans-serif; margin-top: 3px;">{pt_record['full_name']}</div>
        <div style="font-size: 12px; color: #666666; margin-top: 3px;">
            <b>ID:</b> <code>{pt_record['patient_id']}</code> | <b>Age/Sex:</b> {pt_record['age']}Y ({pt_record['gender']})
        </div>
        <div style="font-size: 12px; color: #2F80ED; font-weight: 500; margin-top: 4px;">
            <b>Condition:</b> {pt_record['diagnosis_history']}
        </div>
        <div style="font-size: 11px; color: #DC2626; margin-top: 4px; font-weight: 600;">
            ⚠️ Allergies: {pt_record['allergies'] or 'None recorded'}
        </div>
    </div>
    """, unsafe_allow_html=True)

st.sidebar.markdown("---")
with st.sidebar.expander("⚙️ Hospital System Status & AI Keys", expanded=False):
    from backend.app.services.rag_service import rag_service
    
    gemini_key_input = st.text_input(
        "🔑 Google Gemini API Key:",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        placeholder="Paste your API key here (AIzaSy...)",
        help="Add your Google Gemini API key to enable dynamic AI oncology questions and answers."
    )
    if gemini_key_input:
        rag_service.set_gemini_key(gemini_key_input)
        os.environ["GEMINI_API_KEY"] = gemini_key_input

    active_provider = rag_service.get_active_provider_name()
    st.markdown(f"**AI Medical Assistant:** {active_provider}")
    st.markdown("**Hospital Database:** 🟢 Connected (`SQLite EHR`)")
    st.markdown("**Clinical Guidelines:** 🟢 Active (`NCCN & ASTRO Standards`)")
    st.markdown("**Tumor Detection AI:** 🟢 Ready (`Deep Learning Vision`)")
    st.markdown("**Hospital Reports:** 🟢 Ready (`PDF & Medical Export`)")

# Lazy import and reload views to guarantee fresh state
import importlib
import frontend.views.doctor_view as dv_module
import frontend.views.patient_view as pv_module
import frontend.views.admin_view as av_module
importlib.reload(dv_module)
importlib.reload(pv_module)
importlib.reload(av_module)

render_doctor_view = dv_module.render_doctor_view
render_patient_view = pv_module.render_patient_view
render_admin_view = av_module.render_admin_view

# Render Active Workspace
if "Doctor" in role_selection:
    render_doctor_view()
elif "Patient" in role_selection:
    render_patient_view()
else:
    render_admin_view()
