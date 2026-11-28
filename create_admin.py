from app.database import SessionLocal
from app import models
from app.security import hash_password

db = SessionLocal()

db.add(models.User(
    name="Admin",
    email="admin@example.com",
    phone="0000000000",
    address="-",
    password=hash_password("ChangeMe123!"),
    role="admin"
))
db.commit()

print("Admin created")