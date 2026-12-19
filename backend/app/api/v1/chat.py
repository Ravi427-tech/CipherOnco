from fastapi import APIRouter, Depends, HTTPException, status
from backend.app.schemas.health_schemas import DoctorChatRequest, PatientChatRequest, ChatResponse
from backend.app.services.rag_service import rag_service
from backend.app.core.auth import get_current_account, require_patient_session, require_roles
from backend.app.services.vector_store import vector_store_service

router = APIRouter(prefix="/chat", tags=["Groq Clinical Copilot"])

@router.post("/doctor", response_model=ChatResponse)
async def doctor_clinical_copilot(payload: DoctorChatRequest, account: dict = Depends(require_roles("doctor"))):
    """
    Clinical Decision Support (CDS) Assistant endpoint powered by Groq llama-3.3-70b-versatile.
    Injects DICOM metadata, model confidence scores, and SHAP attributions into context.
    """
    try:
        user_msg = payload.messages[-1].content if payload.messages else "Explain diagnosis"
        rag_messages = rag_service.build_doctor_rag_prompt(user_msg, payload.diagnosis_context)
        reply_content = rag_service.generate_groq_completion(rag_messages)

        return ChatResponse(
            reply=reply_content,
            persona="Doctor Clinical Decision Support",
            sources_used=vector_store_service.search_clinical_knowledge(user_msg, top_k=3)
        )
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Groq Doctor Copilot Error: {str(e)}"
        )

@router.post("/patient", response_model=ChatResponse)
async def patient_assistant_copilot(payload: PatientChatRequest, account: dict = Depends(require_roles("patient"))):
    """
    Patient Layperson Explainer endpoint powered by Groq llama-3.3-70b-versatile.
    Translates diagnostic findings into accessible language with medical disclaimers.
    """
    try:
        require_patient_session(account, payload.patient_id or "")
        user_msg = payload.messages[-1].content if payload.messages else "Summarize scan results"
        rag_messages = rag_service.build_patient_rag_prompt(user_msg, payload.diagnosis_summary)
        reply_content = rag_service.generate_groq_completion(rag_messages)

        return ChatResponse(
            reply=reply_content,
            persona="Patient Health Assistant",
            sources_used=[]
        )
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Groq Patient Assistant Error: {str(e)}"
        )
