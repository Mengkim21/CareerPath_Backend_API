from fastapi import Header, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import User
from datetime import datetime, timedelta, timezone
import os
import bcrypt
import jwt

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# Passowrd hashing
def hash_password(plain_password: str) -> str:
  salt = bcrypt.gensalt(rounds=12)
  hashed = bcrypt.hashpw(plain_password.encode('utf-8'), salt)
  return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
  if not hashed_password:
    return False
  return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

# JWT Generation
def create_access_token(data: dict) -> str:
  to_encode = data.copy()
  expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
  to_encode.update({'exp': expire})

  encode_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
  return encode_jwt

# Token verification
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> User:
  credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Invalid or expired authentication token.",
    headers={"WWW-Authenticate": "Bearer"},
  )
  try:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    user_email: str = payload.get("sub")
    if user_email is None:
      raise credentials_exception
  except jwt.PyJWKError:
    raise credentials_exception

  user = db.query(User).filter(User.email == user_email).first()
  if user is None:
    raise credentials_exception
  return user

class RequireRole:
  """
  Role-Based Access Control (RBAC) Dependency.
  Usage: Depends(RequireRole(["admin"]))
  """
  def __init__(self, allowed_roles: list[str]):
    self.allowed_roles = allowed_roles

  def __call__(self, current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in self.allowed_roles:
      raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=f"Access denied. Requires one of roles: {self.allowed_roles}. Your role: '{current_user.role}'"
      )
    return current_user