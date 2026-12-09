from app.database import SessionLocal, engine, Base
from app import models
from app.security import hash_password

# make sure all tables exist
Base.metadata.create_all(bind=engine)

EMAIL = "admin@example.com"
PASSWORD = "ChangeMe123!"

db = SessionLocal()

admin = db.query(models.User).filter(models.User.email == EMAIL).first()

if admin:
    admin.password = hash_password(PASSWORD)
    admin.role = "admin"
    db.commit()
    print("Admin already existed. Password and role were reset:", EMAIL)
else:
    db.add(models.User(
        name="Admin",
        email=EMAIL,
        phone="0000000000",
        address="-",
        password=hash_password(PASSWORD),
        role="admin"
    ))
    db.commit()
    print("Admin created:", EMAIL)

db.close()