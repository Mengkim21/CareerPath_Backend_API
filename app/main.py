from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.documents import router as documents_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.auth import router as auth_router
from app.api.v1.interviews import router as interviews_router

app = FastAPI(
  title="CareerPath API",
  description="Localized Career Readiness & AI Mock Interviewer API for Cambodian graduates",
  version="1.0.0"
)

# Enable CORS
app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

# Register API Routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(interviews_router, prefix="/api/v1")

@app.get("/", tags=["Health Check"])
def health_check():
  return {
    "status": "healthy",
    "service": "CareerPath API",
    "version": "1.0.0"
  }