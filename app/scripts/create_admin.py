import os 
import sys
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.models import User

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def create_super_admin():
  print("===================================")
  print("CareerPath Super Admin Account Creator")
  print("===================================")

  email = input("Enter Admin Email: ").strip()
  full_name = input("Enter Admin Full Name: ").strip()
  password = input("Enter Admin Password: ").strip()

  if not email or not password or not full_name:
    print("All fields are required!")
    return

  db = SessionLocal()
  try:
    user = db.query(User).filter(User.email == email).first()
    if user:
      user.role = "admin"
      user.password_hash = hash_password(password)
      user.full_name = full_name
      db.commit()
      print(f"\nExisting user '{email}' successfully upgrade to ADMIN")
    else:
      new_admin = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role="admin"
      )
      db.add(new_admin)
      db.commit()
      print(f"\nSuper Admin '{email}' created successfully")

  except Exception as e:
    db.rollback()
    print(f"\nFailed to create admin: {e}")
  finally:
    db.close()

if __name__ == "__main__":
  create_super_admin()