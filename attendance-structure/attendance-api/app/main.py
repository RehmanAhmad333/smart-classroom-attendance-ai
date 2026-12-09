from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.db.session import SessionLocal
from app.core.errors import AppError, app_error_handler
from sqlalchemy import text
import time
import uuid

from app.api.v1 import teacher, edge

app = FastAPI(title="Gala Attendance API", version="1.0.0")

# CORS Setup for Waleed's Vite Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development; restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request ID Middleware (Section 7.2: request_id is echoed in the header)
@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-Id"] = request.state.request_id
    return response

# Register the Global Error Handler
app.add_exception_handler(AppError, app_error_handler)

# Section 7.9: Endpoint 21 - GET /healthz
@app.get("/healthz", operation_id="healthz")
def healthz():
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {"status": "ok", "db": "ok", "version": "0.1.0", "time": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "db": "error", "version": "0.1.0"}
        )


app.include_router(teacher.router, prefix="/api/v1")
app.include_router(edge.router, prefix="/api/v1") 