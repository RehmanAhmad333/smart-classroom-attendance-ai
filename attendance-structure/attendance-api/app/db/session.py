from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# Section 6.3: All instants are stored as timestamptz in UTC. The database session runs with TimeZone=UTC.
engine = create_engine(
    settings.database_url,
    connect_args={"options": "-c timezone=UTC"}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()