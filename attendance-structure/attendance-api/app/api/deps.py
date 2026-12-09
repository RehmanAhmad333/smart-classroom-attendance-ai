from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.db.models import User
from app.core.errors import AppError

from fastapi import Header
import hashlib
from app.db.models import EdgeAgent

security = HTTPBearer()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id = payload.get("sub")
        if not user_id:
            raise AppError(code="auth.token_invalid", message="Token missing subject", status_code=401)
    except jwt.ExpiredSignatureError:
        raise AppError(code="auth.token_expired", message="Token expired", status_code=401)
    except jwt.InvalidTokenError:
        raise AppError(code="auth.token_invalid", message="Invalid token", status_code=401)
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise AppError(code="auth.token_invalid", message="User not found", status_code=401)
    return user

def require_teacher(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "teacher":
        raise AppError(code="auth.forbidden", message="Requires teacher role", status_code=403)
    return current_user


def get_current_agent(x_agent_key: str = Header(...), db: Session = Depends(get_db)) -> EdgeAgent:
    # 1. Raw key ko Hash mein badla
    key_hash = hashlib.sha256(x_agent_key.encode()).hexdigest()
    
    # 2. Database mein dhoonda
    agent = db.query(EdgeAgent).filter(EdgeAgent.key_hash == key_hash, EdgeAgent.is_active == True).first()
    
    # 3. Agar nahi mila toh 401 error
    if not agent:
        raise AppError(code="edge.unauthorized", message="Invalid Agent Key", status_code=401)
    return agent