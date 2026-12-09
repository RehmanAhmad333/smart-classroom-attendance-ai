import jwt
from datetime import datetime, timedelta, timezone
from app.db.session import SessionLocal
from app.db.models import User
from app.core.config import settings

db = SessionLocal()
# Database se pehla Teacher nikal rahe hain
teacher_user = db.query(User).filter(User.role == "teacher").first()

if not teacher_user:
    print("Koi Teacher database mein nahi mila! Pehle seed script run karein.")
else:
    # Asal ID aur Asal Secret use karke token bana rahe hain
    token = jwt.encode(
        {
            'sub': str(teacher_user.id), 
            'role': 'teacher', 
            'exp': datetime.now(timezone.utc) + timedelta(hours=24)
        },
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm
    )
    print("\nYeh raha aapka VALID TOKEN:\n")
    print(token)
    print("\n(Is token ko copy karein aur Postman ke Authorization tab mein daalein)")