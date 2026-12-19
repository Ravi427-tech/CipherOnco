import os
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseModel):
    PROJECT_NAME: str = "Major Project - Clinical AI & Interoperability Platform"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    
    # Google Gemini API Settings
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    
    # Groq Cloud API Settings
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

    # Twilio Verify API (SMS one-time passwords)
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_VERIFY_SERVICE_SID: str = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")

    # Optional DICOMweb PACS connection. Configure secrets in the private .env file.
    PACS_DICOMWEB_URL: str = os.getenv("PACS_DICOMWEB_URL", "")
    PACS_DICOMWEB_BEARER_TOKEN: str = os.getenv("PACS_DICOMWEB_BEARER_TOKEN", "")
    PACS_DICOMWEB_USERNAME: str = os.getenv("PACS_DICOMWEB_USERNAME", "")
    PACS_DICOMWEB_PASSWORD: str = os.getenv("PACS_DICOMWEB_PASSWORD", "")

    # Set to a PostgreSQL DSN to use PostgreSQL instead of the local SQLite demo store.
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")

    # Development fallback only. Set a long random value in ACCESS_TOKEN_SECRET for deployments.
    ACCESS_TOKEN_SECRET: str = os.getenv("ACCESS_TOKEN_SECRET", "careai-local-development-secret-change-before-deployment")
    ACCESS_TOKEN_TTL_SECONDS: int = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "3600"))
    
    # Synthetic-only federated analytics site labels.
    FL_TENANTS: list[str] = ["Hospital_Alpha", "Clinic_Beta", "Oncology_Center_Gamma"]
    FL_MAX_PARAMETERS: int = int(os.getenv("FL_MAX_PARAMETERS", "256"))
    FL_MIN_LOCAL_EXAMPLES: int = int(os.getenv("FL_MIN_LOCAL_EXAMPLES", "20"))

settings = Settings()
