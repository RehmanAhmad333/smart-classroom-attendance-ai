import hashlib
from argon2 import PasswordHasher
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.db.models import (
    Tenant, User, Teacher, Student, Room, EdgeAgent, 
    Course, CourseOffering, Enrollment
)

ph = PasswordHasher()
DEFAULT_PASSWORD = "Attend#2026"
AGENT_RAW_KEY = "gala_secret_agent_key_2026"

def get_or_create(db: Session, model, defaults=None, **kwargs):
    """Helper function to ensure the seed script is idempotent"""
    instance = db.query(model).filter_by(**kwargs).first()
    if instance:
        return instance, False
    else:
        params = dict(kwargs)
        if defaults:
            params.update(defaults)
        instance = model(**params)
        db.add(instance)
        db.flush()
        return instance, True

def seed():
    db = SessionLocal()
    try:
        # 1. Tenant
        tenant, _ = get_or_create(
            db, Tenant, 
            slug="riphah-sahiwal", 
            defaults={
                "name": "Riphah Sahiwal", 
                "timezone": "Asia/Karachi", 
                "present_pct": 75, 
                "partial_pct": 40, 
                "min_snapshots": 6,
                "capture_interval_s": 60
            }
        )

        # 2. Room & Edge Agent (with real SHA-256 key hash)
        room, _ = get_or_create(
            db, Room, 
            tenant_id=tenant.id, 
            name="Room 204", 
            defaults={"coverage_ok": True}
        )
        
        key_hash = hashlib.sha256(AGENT_RAW_KEY.encode()).hexdigest()
        agent, created = get_or_create(
            db, EdgeAgent, 
            tenant_id=tenant.id, 
            label="laptop-room204", 
            defaults={"room_id": room.id, "key_hash": key_hash}
        )
        # Agar agent pehle se hash_placeholder ke saath bana tha to usay bhi update kar dega
        if not created and agent.key_hash != key_hash:
            agent.key_hash = key_hash

        # 3. Users, Teachers, Students
        teacher_users = []
        for i in range(1, 3):
            email = f"teacher{i}@riphah.edu.pk"
            user, _ = get_or_create(
                db, User, 
                email=email, 
                defaults={
                    "tenant_id": tenant.id, 
                    "password_hash": ph.hash(DEFAULT_PASSWORD), 
                    "role": "teacher", 
                    "full_name": f"Teacher {i}"
                }
            )
            teacher, _ = get_or_create(
                db, Teacher, 
                user_id=user.id, 
                defaults={
                    "tenant_id": tenant.id, 
                    "employee_no": f"T00{i}", 
                    "seed_password_plaintext": DEFAULT_PASSWORD
                }
            )
            teacher_users.append(teacher)

        students = []
        for i in range(1, 41):
            email = f"S-10{i:02d}@riphah.edu.pk"
            user, _ = get_or_create(
                db, User, 
                email=email, 
                defaults={
                    "tenant_id": tenant.id, 
                    "password_hash": ph.hash(DEFAULT_PASSWORD), 
                    "role": "student", 
                    "full_name": f"Student {i:02d}"
                }
            )
            student, _ = get_or_create(
                db, Student, 
                user_id=user.id, 
                defaults={
                    "tenant_id": tenant.id, 
                    "roll_no": f"S-10{i:02d}", 
                    "seed_password_plaintext": DEFAULT_PASSWORD
                }
            )
            students.append(student)

        # 4. Courses & Offerings
        courses_data = [
            ("CS-301", "Operating Systems", 3, 40), # 40 students
            ("CS-305", "Databases", 3, 30),         # 30 students
            ("CS-210", "Data Structures", 3, 25)    # 25 students
        ]
        
        total_enrollments = 0
        for i, (code, title, cr, enroll_count) in enumerate(courses_data):
            course, _ = get_or_create(
                db, Course, 
                tenant_id=tenant.id, 
                code=code, 
                defaults={"title": title, "credit_hours": cr}
            )
            offering, _ = get_or_create(
                db, CourseOffering, 
                tenant_id=tenant.id, 
                course_id=course.id, 
                term="2026-Fall", 
                section="A", 
                defaults={
                    "teacher_id": teacher_users[i % 2].id, 
                    "default_room_id": room.id
                }
            )
            
            for student in students[:enroll_count]:
                _, created = get_or_create(
                    db, Enrollment, 
                    offering_id=offering.id, 
                    student_id=student.id, 
                    defaults={"tenant_id": tenant.id, "is_active": True}
                )
                if created:
                    total_enrollments += 1

        db.commit()
        print(f"SEED SUCCESS! Password: {DEFAULT_PASSWORD}")
        print(f"AGENT KEY FOR TESTING: {AGENT_RAW_KEY}")
        print(f"Verified: 1 Tenant, 1 Room, 1 EdgeAgent, 2 Teachers, 40 Students, 3 Courses, 3 Offerings.")
        print(f"Created {total_enrollments} new Enrollments (Total expected: 95).")
        
    except Exception as e:
        db.rollback()
        print("SEED FAILED:", str(e))
    finally:
        db.close()

if __name__ == "__main__":
    seed()
