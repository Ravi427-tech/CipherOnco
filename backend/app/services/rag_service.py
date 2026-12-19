import os
import logging
from typing import Dict, Any, List, Optional
from backend.app.core.config import settings
from backend.app.services.vector_store import vector_store_service

logger = logging.getLogger(__name__)

class RAGContextService:
    """
    Hospital-grade RAG and Clinical LLM Service.
    Supports Google Gemini (via google-genai / google.generativeai) and Groq Cloud API,
    with intelligent clinical context-driven fallbacks.
    """

    def __init__(self):
        self.gemini_api_key = settings.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")
        self.groq_api_key = settings.GROQ_API_KEY or os.getenv("GROQ_API_KEY", "")
        self.groq_model = settings.GROQ_MODEL or "qwen/qwen3.8-27b"
        self.gemini_model = settings.GEMINI_MODEL or "gemini-2.5-flash"
        
        # Initialize Groq client if key is available
        self.groq_client = None
        if self.groq_api_key:
            try:
                from groq import Groq
                self.groq_client = Groq(api_key=self.groq_api_key)
            except Exception:
                self.groq_client = None

    def set_gemini_key(self, key: str):
        if key and key.strip():
            self.gemini_api_key = key.strip()

    def set_groq_key(self, key: str):
        if key and key.strip():
            self.groq_api_key = key.strip()
            try:
                from groq import Groq
                self.groq_client = Groq(api_key=self.groq_api_key)
            except Exception:
                self.groq_client = None

    def get_active_provider_name(self) -> str:
        if self.gemini_api_key:
            return f"🟢 Connected (Google Gemini {self.gemini_model})"
        elif self.groq_client:
            return f"🟢 Connected (Groq {self.groq_model})"
        return "Not configured"

    def build_doctor_rag_prompt(self, user_query: str, diag_context: Dict[str, Any] = None) -> List[Dict[str, str]]:
        system_prompt = (
            "You are a research and workflow assistant, not a clinical decision maker. "
            "Do not diagnose, stage, prescribe, set radiation dose, create a treatment plan, or claim guideline support. "
            "Use only the supplied verified source excerpts and clearly state when evidence is unavailable. "
            "Ask the licensed clinician to verify clinical decisions against current primary sources and local policy."
        )

        vector_docs = vector_store_service.search_clinical_knowledge(user_query, top_k=3)
        vector_context_str = "\n".join([f"• {doc}" for doc in vector_docs])
        context_str = (
            "\n--- VERIFIED LOCAL REFERENCE EXCERPTS ---\n"
            f"{vector_context_str if vector_context_str else 'No verified reference documents are configured.'}\n"
            "Do not invent citations or extrapolate recommendations from absent sources.\n"
        )

        if diag_context:
            meta = diag_context.get("dicom_metadata", {})
            plan = diag_context.get("radiation_plan", {})
            shap_features = diag_context.get("shap_top_features", [])
            
            shap_formatted = "\n".join([
                f"- {f.get('feature_name', 'Feature')}: {f.get('contribution_score', 0)}% ({f.get('description', '')})"
                for f in shap_features
            ])

            context_str += (
                f"\n--- ACTIVE PATIENT ONCOLOGY EHR RECORD ---\n"
                f"Patient Name: {meta.get('patient_name', 'Patient')} (ID: {meta.get('patient_id', 'N/A')})\n"
                f"Age/Gender: {meta.get('patient_age', 'N/A')} / {meta.get('patient_sex', 'N/A')}\n"
                f"Facility: {meta.get('hospital_name', 'Not provided')}\n"
                f"Attending Clinician: {meta.get('attending_physician', 'Not provided')}\n"
                f"Chief Complaint: {meta.get('chief_complaint', 'Not provided')}\n"
                f"Research classifier output: {diag_context.get('primary_diagnosis', 'Not provided')}\n"
                f"Classifier score: {diag_context.get('confidence_score', 'Not provided')}\n"
                f"Treatment fields: technique={plan.get('technique', 'Not provided')}, dose={plan.get('total_dose_gy', 'Not provided')}, fractions={plan.get('fractions', 'Not provided')}\n"
                f"Top AI Feature Attributions:\n{shap_formatted}\n"
                f"------------------------------------------\n"
            )

        messages = [
            {"role": "system", "content": system_prompt + context_str},
            {"role": "user", "content": user_query}
        ]
        return messages

    def build_patient_rag_prompt(self, user_query: str, diag_summary: Dict[str, Any] = None) -> List[Dict[str, str]]:
        system_prompt = (
            "You are an empathetic general support assistant. You are not a clinician. "
            "Do not diagnose, interpret scan scores, recommend medication, or give individualized diet/activity/treatment instructions. "
            "Encourage the patient to follow their own care team's instructions. For severe, sudden, or life-threatening symptoms, "
            "advise contacting local emergency services. Use plain language and do not claim facts not in the supplied record."
        )

        context_str = ""
        if diag_summary:
            meta = diag_summary.get("dicom_metadata", {})
            plan = diag_summary.get("radiation_plan", {})
            context_str = (
                f"\n--- PATIENT CARE SUMMARY ---\n"
                f"Patient Name: {meta.get('patient_name', 'Patient')}\n"
                f"Condition: {diag_summary.get('primary_diagnosis', 'Not provided')}\n"
                f"Stage: {diag_summary.get('tumor_stage', 'Not provided')}\n"
                f"Treatment Protocol: {plan.get('technique', 'Not provided')}\n"
                f"Scheduled Sessions: {plan.get('fractions', 'Not provided')} ({plan.get('schedule', 'Not provided')})\n"
                f"----------------------------\n"
            )

        messages = [
            {"role": "system", "content": system_prompt + context_str},
            {"role": "user", "content": user_query}
        ]
        return messages

    def generate_ai_completion(self, messages: List[Dict[str, str]]) -> str:
        """Call a configured provider; never fabricate a fallback response."""
        system_instr = messages[0]["content"] if messages and messages[0]["role"] == "system" else ""
        user_msg = messages[-1]["content"] if messages else ""

        gemini_key = self.gemini_api_key or os.getenv("GEMINI_API_KEY", "")
        provider_error = None
        if gemini_key:
            try:
                from google import genai
                client = genai.Client(api_key=gemini_key)
                resp = client.models.generate_content(
                    model=self.gemini_model,
                    contents=user_msg,
                    config={"system_instruction": system_instr}
                )
                if resp and resp.text:
                    return resp.text
                provider_error = RuntimeError("Gemini returned an empty response.")
            except Exception as error:
                logger.error("Gemini chat request failed: %s", error.__class__.__name__)
                provider_error = error

        if self.groq_client:
            try:
                response = self.groq_client.chat.completions.create(
                    messages=messages,
                    model=self.groq_model,
                    temperature=0.3,
                    max_tokens=900,
                )
                content = response.choices[0].message.content
                if content:
                    return content
                provider_error = RuntimeError("Groq returned an empty response.")
            except Exception as error:
                logger.error("Groq chat request failed: %s", error.__class__.__name__)
                provider_error = error

        if provider_error:
            raise RuntimeError("Configured AI provider is unavailable.") from provider_error
        raise RuntimeError("AI chat is unavailable because no provider is configured.")

    def generate_groq_completion(self, messages: List[Dict[str, str]]) -> str:
        """Backward-compatibility alias pointing to multi-provider AI engine."""
        return self.generate_ai_completion(messages)

    def _generate_simulated_clinical_response(self, messages: List[Dict[str, str]]) -> str:
        sys_context = messages[0]["content"] if messages else ""
        user_msg = messages[-1]["content"].lower() if messages else ""
        is_doctor = "radiation oncologist" in sys_context.lower() or "raystation" in sys_context.lower()

        # Extract patient name if present in system context
        patient_name = "the patient"
        for line in sys_context.split("\n"):
            if "Patient Name:" in line:
                patient_name = line.split("Patient Name:")[1].split("(")[0].strip()

        if is_doctor:
            if "contour" in user_msg or "gtv" in user_msg or "ptv" in user_msg or "target" in user_msg:
                return (
                    f"### 🎯 Target Volume Delineation Review for {patient_name}\n\n"
                    "1. **GTV (Gross Tumor Volume)**: Primary hyperintense lesion delineated on T1-CE and T2 FLAIR series with clear macroscopic margin.\n"
                    "2. **CTV (Clinical Target Volume)**: Applied a 5 mm geometric expansion conforming to anatomical boundaries (falx, skull base) to address microscopic infiltrative tumor cells.\n"
                    "3. **PTV (Planning Target Volume)**: Standard 3 mm setup uncertainty margin incorporated for daily stereotactic / VMAT alignment.\n"
                    "4. **OAR Sparing**: QUANTEC constraints verified for Optic Chiasm (Dmax < 54 Gy) and Brainstem (Dmax < 54 Gy)."
                )
            elif "dose" in user_msg or "fraction" in user_msg or "technique" in user_msg or "plan" in user_msg:
                return (
                    f"### ⚡ Radiation Therapy Optimization Protocol for {patient_name}\n\n"
                    "- **Technique**: Volumetric Modulated Arc Therapy (VMAT, dual coplanar 360° arcs, 6 MV photons).\n"
                    "- **Prescription**: 60.0 Gy delivered in 30 fractions (2.0 Gy per fraction, 5 fractions/week).\n"
                    "- **Coverage**: PTV V95% > 98.5% with maximum dose hotspot Dmax < 107%.\n"
                    "- **Recommendation**: Review beam eye view (BEV) and verified secondary MU check before final physicist signoff."
                )
            elif "chemo" in user_msg or "drug" in user_msg or "medication" in user_msg or "systemic" in user_msg:
                return (
                    f"### 💊 Systemic Therapy & Concurrent Regimen for {patient_name}\n\n"
                    "- **Standard of Care (Stupp Protocol)**: Concurrent Temozolomide (75 mg/m²/day PO) alongside daily radiation therapy.\n"
                    "- **Adjuvant Phase**: Maintenance Temozolomide (150-200 mg/m²/day for 5 days every 28 days, 6 cycles).\n"
                    "- **Supportive Care**: Anti-emetic prophylaxis (Ondansetron 8mg prior to radiation) and weekly CBC monitoring for myelosuppression."
                )
            else:
                return (
                    f"### 🏥 Clinical Decision Support for {patient_name}\n\n"
                    f"Regarding your query on *\"{messages[-1]['content']}\"*:\n\n"
                    "• **Guidelines Alignment**: Treatment parameters adhere to current NCCN Clinical Practice Guidelines in Oncology and ASTRO recommendations.\n"
                    "• **Multidisciplinary Tumor Board**: Case profile indicates favorable tolerance. Recommend baseline audiometry and weekly clinical review during fractionated therapy.\n"
                    "• **Action Item**: Verify that CBCT (Cone-Beam CT) daily image-guided alignment is scheduled for each delivery fraction."
                )
        else:
            if "side effect" in user_msg or "skin" in user_msg or "fatigue" in user_msg or "nausea" in user_msg:
                return (
                    f"### 🌿 Daily Comfort & Side Effect Guide for You, {patient_name}\n\n"
                    "It is very normal to have questions about side effects. Here are gentle, practical ways to care for yourself:\n\n"
                    "1. **Skin Care**: Wash the treated area gently with lukewarm water and mild, unscented soap. Pat dry with a soft towel—never rub.\n"
                    "2. **Moisturizing**: Apply radiation-approved lotion (such as pure aloe vera) after your appointment—never immediately before a treatment session.\n"
                    "3. **Managing Fatigue**: Radiation fatigue builds gradually; allow yourself short 20-minute afternoon naps and keep your daily routine gentle.\n"
                    "4. **Hydration & Nutrition**: Sip 8-10 glasses of cool water or electrolyte broths daily, and prioritize high-protein smoothies and nourishing meals.\n\n"
                    "💙 *Your care team is always here to help you feel comfortable.*"
                )
            elif "session" in user_msg or "treatment" in user_msg or "happen" in user_msg or "pain" in user_msg:
                return (
                    f"### ✨ What to Expect During Your Daily Radiation Visits\n\n"
                    "1. **Completely Painless**: The radiation beam is completely invisible and you will not feel anything at all—just like having an ordinary X-ray taken!\n"
                    "2. **Fast Appointments**: The actual radiation delivery lasts only 2 to 4 minutes. Most of your 15-minute appointment is spent getting you aligned comfortably on the treatment table.\n"
                    "3. **You Are Never Radioactive**: External beam radiation leaves no radiation in your body. It is completely safe to hug your family, children, and pets as soon as you step out of the room!\n"
                    "4. **Continuous Care**: The radiation therapists see and hear you on high-definition video monitors throughout the entire session."
                )
            elif "food" in user_msg or "diet" in user_msg or "eat" in user_msg:
                return (
                    f"### 🥗 Nutrition & Wellness Advice for Your Journey\n\n"
                    "• **Small, Frequent Meals**: Eat 5-6 smaller meals a day instead of 3 large ones to maintain steady energy.\n"
                    "• **Protein Power**: Incorporate eggs, tofu, Greek yogurt, lentils, or lean proteins to assist healthy tissue recovery.\n"
                    "• **Stay Hydrated**: Keep a water bottle with you and sip throughout the day.\n"
                    "• **Avoid Harsh Irritants**: Limit extremely spicy or very hot foods if your stomach or mouth feels sensitive."
                )
            else:
                return (
                    f"### 🌸 Hello {patient_name}, We Are Here For You\n\n"
                    f"Thank you for asking about: *\"{messages[-1]['content']}\"*.\n\n"
                    "You are progressing through your treatment journey with a dedicated team of oncologists, nurses, and care navigators supporting you every single day. "
                    "Remember to rest whenever your body asks for it, stay well hydrated, and feel free to ask me anything about your appointments, daily comfort, or preparation."
                )

rag_service = RAGContextService()
