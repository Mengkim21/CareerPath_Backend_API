from fastapi import APIRouter, status, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Document, User, JobRole
from app.schemas.document import ExtractedCandidateData, DocumentUploadResponse, DocumentUpdateRequest
from app.services.pdf_service import extract_text_from_upload
from app.services.ai_service import extract_competencies_from_text
from typing import List
from datetime import datetime, timezone
from app.schemas.audit import BulletRewrite, AuditResponse, AuditRequest
from app.services.audit_service import generate_ats_audit
from app.core.security import get_current_user
import uuid

router = APIRouter(prefix="/documents", tags=["Documents"])

def get_accessible_document(
    document_id: uuid.UUID,
    db: Session,
    current_user: User
) -> Document:
  query = db.query(Document).filter(Document.id == document_id)

  if current_user.role != "admin":
    query = query.filter(Document.user_id == current_user.id)

  doc = query.first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found."
    )

  return doc

@router.post(
  "/upload",
  response_model=DocumentUploadResponse,
  status_code=status.HTTP_201_CREATED,
  summary="Upload and parse a resume and transcript PDF"
)
async def upload_document(
  file: UploadFile = File(..., description="PDF File (Resume or Transcript)"),
  doc_type: str = Form("resume", description="Either 'resume' or 'transcript'"),
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  # Extract text from PDF in memory
  raw_text = await extract_text_from_upload(file)

  # Extract structured competencies using Groq AI
  extracted_data: ExtractedCandidateData = extract_competencies_from_text(raw_text)

  # Save to Neon database
  new_doc = Document(
    user_id=current_user.id,
    doc_type=doc_type,
    file_name=file.filename,
    raw_text=raw_text,
    parsed_skills=extracted_data.parsed_skills,
    parsed_coursework=extracted_data.parsed_coursework,
    gpa=extracted_data.gpa,
    major=extracted_data.major
  )

  db.add(new_doc)
  db.commit()
  db.refresh(new_doc)

  # Return standardized response
  return DocumentUploadResponse(
    document_id=new_doc.id,
    user_id=current_user.id,
    file_name=new_doc.file_name,
    doc_type=new_doc.doc_type,
    extracted_data=extracted_data,
    created_at=new_doc.created_at
  )

# List all documents uploaded by user
@router.get(
  "/",
  response_model=List[DocumentUploadResponse],
  status_code=status.HTTP_200_OK,
  summary="Get all uploaded documents"
)
def get_all_documents(
  db: Session = Depends(get_db), 
  current_user: User = Depends(get_current_user)
):
  documents = db.query(Document).filter(Document.user_id == current_user.id).all()

  response = []
  for doc in documents:
    response.append(DocumentUploadResponse(
      document_id=doc.id,
      user_id=doc.user.id,
      file_name=doc.file_name,
      doc_type=doc.doc_type,
      extracted_data=ExtractedCandidateData(
        full_name=current_user.full_name,
        major=doc.major,
        gpa=float(doc.gpa) if doc.gpa else None,
        parsed_skills=doc.parsed_skills or [],
        parsed_coursework=doc.parsed_coursework or []
      ),
      created_at=doc.created_at
    ))
  return response

# Get a single document by its UUID
@router.get(
  "/{document_id}",
  response_model=DocumentUploadResponse,
  status_code=status.HTTP_200_OK,
  summary="Get a specific document by ID"
)
def get_document_by_id(
  document_id: uuid.UUID, 
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)  
):
  doc = get_accessible_document(document_id, db, current_user)

  return DocumentUploadResponse(
    document_id=doc.id,
    user_id=doc.user.id,
    file_name=doc.file_name,
    doc_type=doc.doc_type,
    extracted_data=ExtractedCandidateData(
      full_name=doc.user.full_name,
      major=doc.major,
      gpa=float(doc.gpa) if doc.gpa else None,
      parsed_skills=doc.parsed_skills or [],
      parsed_coursework=doc.parsed_coursework or []
    ),
    created_at=doc.created_at
  )

# Update: Manually edit/correct parsed skills, major, or GPA
@router.patch(
  "/{document_id}",
  response_model=DocumentUpdateRequest,
  summary="Correct or edit extracted document details"
)
async def update_document(
  document_id: uuid.UUID,
  payload: DocumentUpdateRequest,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user) 
):
  doc = get_accessible_document(document_id, db, current_user)

  # Update only fields that were provided in request
  update_data = payload.model_dump(exclude_unset=True)

  for field, value in update_data.items():
    setattr(doc, field, value)

  db.commit()
  db.refresh(doc)

  # Safely get the user's name (with a fallback if relationship is not loaded)
  candidate_name = doc.user.full_name if doc.user else "Candidate"
  
  return DocumentUploadResponse(
    document_id=doc.id,
    user_id=doc.user.id,
    file_name=doc.file_name,
    doc_type=doc.doc_type,
    extracted_data=ExtractedCandidateData(
      full_name=candidate_name,
      major=doc.major,
      gpa=float(doc.gpa) if doc.gpa is not None else None,
      parsed_skills=doc.parsed_skills or [],
      parsed_coursework=doc.parsed_coursework or []
    ),
    created_at=doc.created_at
  )

# Delete a document
@router.delete(
  "/{document_id}",
  status_code=status.HTTP_200_OK,
  summary="Delete a document"
)
def delete_document(
  document_id: uuid.UUID, 
  db: Session = Depends(get_db), 
  current_user: User = Depends(get_current_user)
):
  doc = get_accessible_document(document_id, db, current_user)

  db.delete(doc)
  db.commit()
  return {"message": f"Document '{document_id}' deleted successfully."}

# Audit Creation: Run and save ATS audit against a specific job role
@router.post(
  "/{document_id}/audit",
  status_code=status.HTTP_201_CREATED,
  response_model=AuditResponse,
  summary="Run ATS keyword and bullet point audit"
)
def audit_document(
  document_id: uuid.UUID,
  payload: AuditRequest,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  # Verify Document exists and belongs to the authenticated user
  doc = db.query(Document).filter(Document.id == document_id).first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found."
    )

  if doc.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="You do not have the permission to audit this document."
    )

  # Verify target job role exists
  job = db.query(JobRole).filter(JobRole.id == payload.job_role_id).first()
  if not job:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Job Role with id '{payload.job_role_id}' not found."
    )

  # Call AI audit service
  audit_data = generate_ats_audit(
    resume_text=doc.raw_text,
    target_job_title=job.title,
    target_job_skills=job.required_skills or []
  )

  # Data structure for database persistence
  audit_record = {
    "job_role_id": str(job.id),
    "overall_critique": audit_data.overall_critique,
    "missing_keywords": audit_data.missing_keywords,
    "rewritten_bullets": [b.model_dump() for b in audit_data.rewritten_bullets],
    "audited_at": datetime.now(timezone.utc).isoformat()
  }

  doc.ats_audit = audit_record
  db.commit()
  db.refresh(doc)

  return AuditResponse(
    document_id=doc.id,
    job_role_id=job.id,
    overall_critique=audit_data.overall_critique,
    rewritten_bullets=audit_data.rewritten_bullets,
    created_at=datetime.fromisoformat(audit_record["audited_at"])
  )

# Retrieve existing cached ATS audit report
@router.get(
  "/{document_id}/audit",
  response_model=AuditResponse,
  summary="Get cached ATS Audit report for a document"
)
def get_document_audit(
  document_id: uuid.UUID,
  db: Session = Depends(get_db),
  current_user: User = Depends(get_current_user)
):
  doc = db.query(Document).filter(Document.id == document_id).first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found."
    )

  if doc.user_id != current_user.id and current_user.role != "admin":
    raise HTTPException(
      status_code=status.HTTP_403_FORBIDDEN,
      detail="You do not have permission to view this document's audit."
    )

  if not doc.ats_audit or "rewritten_bullets" not in doc.ats_audit:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail="No ATS audit report has been generated for this document yet. Call POST /{id}/audit first."
    )

  cached_audit = doc.ats_audit
  return AuditResponse(
    document_id=doc.id,
    job_role_id=uuid.UUID(cached_audit["job_role_id"]),
    overall_critique=cached_audit["overall_critique"],
    missing_keywords=cached_audit["missing_keywords"],
    rewritten_bullets=[BulletRewrite(**b) for b in cached_audit["rewritten_bullets"]],
    created_at=datetime.fromisoformat(cached_audit["audited_at"])
  )