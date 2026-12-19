from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.db.database import init_db
from backend.app.api.v1.prediction import router as prediction_router
from backend.app.api.v1.reports import router as reports_router
from backend.app.api.v1.chat import router as chat_router
from backend.app.api.v1.patients import router as patients_router
from backend.app.api.v1.scans import router as scans_router
from backend.app.api.v1.treatments import router as treatments_router
from backend.app.api.v1.symptoms import router as symptoms_router
from backend.app.api.v1.appointments import router as appointments_router
from backend.app.api.v1.system import router as system_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.clinical_trials import router as clinical_trials_router
from backend.app.api.v1.pacs import router as pacs_router
from backend.app.api.v1.federated_analytics import router as federated_analytics_router
from backend.app.api.v1.federated_learning import router as federated_learning_router
from backend.app.api.v1.federated_benchmark import router as federated_benchmark_router
from backend.app.agents.federated_learning_agent import federated_learning_agent

# Initialize SQLite database on startup
init_db()
federated_learning_agent.fail_interrupted_rounds()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multi-tenant clinical AI backend with DICOM parsing, FHIR interoperability, SHAP explainability, and Groq Copilot."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include V1 Routers
app.include_router(prediction_router, prefix=settings.API_V1_STR)
app.include_router(reports_router, prefix=settings.API_V1_STR)
app.include_router(chat_router, prefix=settings.API_V1_STR)
app.include_router(patients_router, prefix=settings.API_V1_STR)
app.include_router(scans_router, prefix=settings.API_V1_STR)
app.include_router(treatments_router, prefix=settings.API_V1_STR)
app.include_router(symptoms_router, prefix=settings.API_V1_STR)
app.include_router(appointments_router, prefix=settings.API_V1_STR)
app.include_router(system_router, prefix=settings.API_V1_STR)
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(clinical_trials_router, prefix=settings.API_V1_STR)
app.include_router(pacs_router, prefix=settings.API_V1_STR)
app.include_router(federated_analytics_router, prefix=settings.API_V1_STR)
app.include_router(federated_learning_router, prefix=settings.API_V1_STR)
app.include_router(federated_benchmark_router, prefix=settings.API_V1_STR)

@app.get("/")
async def root():
    return {
        "status": "online",
        "system": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs_url": "/docs"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "groq_configured": bool(settings.GROQ_API_KEY)}
