import uuid
from typing import List
from fastapi import HTTPException, status, Depends, APIRouter
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import RequireRole, get_current_user
from app.schemas.job import JobRoleCreate, JobRoleResponse, JobMatchRequest, JobMatchResponse
from app.models.models import JobRole, JobMatch, User, Document
from app.services.matching_service import evaluate_job_match

router = APIRouter(prefix="/jobs", tags=["Job & Matching"])

# Public: List all curated Cambodian jobs
@router.get("/", response_model=List[JobRoleResponse], summary="List all curated jobs")
def get_all_jobs(db: Session = Depends(get_db)):
    return db.query(JobRole).filter(JobRole.is_active == True).order_by(JobRole.created_at.desc()).all()

# Admin Only: Create a job role
@router.post(
  "/",
  response_model=JobRoleCreate,
  status_code=status.HTTP_201_CREATED,
  summary="[ADMIN ONLY] Add a benchmark job role"
)
def create_job(
  payload: JobRoleCreate,
  db: Session = Depends(get_db),
  admin_user: User = Depends(RequireRole(["admin"]))
):
    new_job = JobRole(
        title=payload.title,
        industry=payload.industry,
        company_type=payload.company_type,
        required_skills=payload.required_skills,
        learning_links=payload.learning_links,
        full_description=payload.full_description
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)
    return new_job

# Admin Only: Delete a job role
@router.delete(
    "/{job_id}",
    status_code=status.HTTP_200_OK,
    summary="[ADMIN ONLY] Delete a job role"
)
def delete_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin_user: User = Depends(RequireRole(["admin"])) 
):
    job = db.query(JobRole).filter(JobRole.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=404, 
            detail="Job not found."
        )
    
    job.is_active = False
    db.commit()

    return {"message": f"Job '{job.title}' archived successfully by Admin."}

# User: Match resume againts a Job Role
@router.post(
    "/match",
    response_model=JobMatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Match a candidate's resume against a job role"
)
def match_resume_to_job(
    payload: JobMatchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    doc = db.query(Document).filter(Document.id == payload.document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    job = db.query(JobRole).filter(JobRole.id == payload.job_role_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job role not found.")

    # Run AI Matching Service
    analysis, match_score = evaluate_job_match(
        candidate_skills=doc.parsed_skills or [],
        candidate_courses=doc.parsed_coursework or [],
        job_skills=job.required_skills or [],
        preferred_courses=[]
    )

    # Save to Neon 'job_matches' table (Snapshot history!)
    new_match = JobMatch(
        document_id=doc.id,
        job_role_id=job.id,
        match_percentage=match_score,
        missing_skills=analysis.missing_skills
    )
    db.add(new_match)
    db.commit()
    db.refresh(new_match)

    return JobMatchResponse(
        match_id=new_match.id,
        document_id=doc.id,
        job_role_id=job.id,
        match_percentage=float(new_match.match_percentage),
        matched_skills=analysis.matched_skills,
        missing_skills=analysis.missing_skills,
        reasoning=analysis.reasoning,
        created_at=new_match.created_at
    )