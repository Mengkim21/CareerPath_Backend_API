from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from app.core.database import get_db
from app.models.models import User
from app.core.security import hash_password, verify_password, create_access_token

router = APIRouter(prefix='/auth', tags=["Authentication"])

class RegisterRequest(BaseModel):
  full_name: str
  email: EmailStr
  password: str

class TokenResponse(BaseModel):
  access_token: str
  token_type: str
  user_role: str
  full_name: str

# Register Endpoint
@router.post(
  "/register", 
  status_code=status.HTTP_201_CREATED,
  response_model=TokenResponse
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
  existing = db.query(User).filter(User.email == payload.email).first()
  if existing:
    raise HTTPException(
      status_code=status.HTTP_400_BAD_REQUEST,
      detail="Email already registered."
    )

  new_user = User(
    full_name=payload.full_name,
    email=payload.email,
    password_hash=hash_password(payload.password),
    role="student"
  )
  db.add(new_user)
  db.commit()
  db.refresh(new_user)

  token = create_access_token(data={"sub": new_user.email, "role": new_user.role})
  return TokenResponse(
    access_token=token,
    token_type="bearer",
    user_role=new_user.role,
    full_name=new_user.full_name
  )

# Login Endpoint
@router.post(
  "/login",
  status_code=status.HTTP_200_OK,
  response_model=TokenResponse
)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
  user = db.query(User).filter(User.email == form_data.username).first()
  if not user or not verify_password(form_data.password, user.password_hash):
    raise HTTPException(
      status_code=status.HTTP_401_UNAUTHORIZED,
      detail="Incorrect email or password",
      headers={"WWW-Authenticate": "Bearer"},
    )

  token = create_access_token(data={"sub": user.email, "role": user.role})
  return TokenResponse(
    access_token=token,
    token_type="bearer",
    user_role=user.role,
    full_name=user.full_name
  )