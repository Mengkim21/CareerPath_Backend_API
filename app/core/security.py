from fastapi import Header, HTTPException, Depends, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.models import User

def get_current_user(
    x_user_email: str = Header(
      default="student@gmail.com",
      description="User email used for authentication/demo identification"
    ),
    db: Session = Depends(get_db)
) -> User:
  """
  Identifies the current user from the request header.
  Automatically creates a demo student or admin if they don't exist yet.
  """
  user = db.query(User).filter(User.email == x_user_email).first()

  if not user:
    is_admin = "admin" in x_user_email.lower()
    user = User(
      full_name="System Admin" if is_admin else "Student",
      email=x_user_email,
      role="admin" if is_admin else "student"
    )
    db.add(user)
    db.commit()
    db.refresh(user)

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