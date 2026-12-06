from fastapi import APIRouter, status, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import Document, User
from app.schemas.document import ExtractedCandidateData, DocumentUploadResponse, DocumentUpdateRequest
from app.services.pdf_service import extract_text_from_upload
from app.services.ai_service import extract_competencies_from_text
from typing import List
import uuid

router = APIRouter(prefix="/documents", tags=["Documents"])

def get_or_create_demo_user(db: Session) -> User:
  """Helper to ensure a demo user exists so we don't need authentication."""
  demo_email = "lebron.james@gmail.com"
  user = db.query(User).filter(User.email == demo_email).first()
  if not user:
    user = User(
      full_name = "Lebron James (Demo Candidate)",
      email = demo_email
    )
    db.add(user)
    db.commit()
    db.refresh(user)
  return user

@router.post(
  "/upload",
  response_model=DocumentUploadResponse,
  status_code=status.HTTP_201_CREATED,
  summary="Upload and parse a resume and transcript PDF"
)
async def upload_document(
  file: UploadFile = File(..., description="PDF File (Resume or Transcript)"),
  doc_type: str = Form("resume", description="Either 'resume' or 'transcript'"),
  db: Session = Depends(get_db)
):
  # Extract text from PDF in memory
  raw_text = await extract_text_from_upload(file)

  # Extract structured competencies using Groq AI
  extracted_data: ExtractedCandidateData = extract_competencies_from_text(raw_text)

  # Retrieve or create demo user
  user = get_or_create_demo_user(db)

  # Save to Neon database
  new_doc = Document(
    user_id=user.id,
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
    user_id=user.id,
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
def get_all_documents(db: Session = Depends(get_db)):
  user = get_or_create_demo_user(db)
  documents = db.query(Document).filter(Document.user_id == user.id).all()

  response = []
  for doc in documents:
    response.append(DocumentUploadResponse(
      document_id=doc.id,
      user_id=doc.user.id,
      file_name=doc.file_name,
      doc_type=doc.doc_type,
      extracted_data=ExtractedCandidateData(
        full_name=user.full_name,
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
def get_document_by_id(document_id: uuid.UUID, db: Session = Depends(get_db)):
  doc = db.query(Document).filter(Document.id == document_id).first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found."
    )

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
  db: Session = Depends(get_db)
):
  doc = db.query(Document).filter(Document.id == document_id).first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found"
    )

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
def delete_document(document_id: uuid.UUID, db: Session = Depends(get_db)):
  doc = db.query(Document).filter(Document.id == document_id).first()
  if not doc:
    raise HTTPException(
      status_code=status.HTTP_404_NOT_FOUND,
      detail=f"Document with ID '{document_id}' not found"
    )

  db.delete(doc)
  db.commit()
  return {"message": f"Document '{document_id}' deleted successfully."}