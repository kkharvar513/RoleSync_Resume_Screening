from uuid import uuid4

import jwt
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.config import settings

api_router = APIRouter()


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    jd_text: str = Field(min_length=20)


class JobDraft(BaseModel):
    job_id: str
    version_id: str
    title: str
    status: str = "draft"


class RequirementDraft(BaseModel):
    criteria: list[dict]


def require_bearer(request: Request) -> str:
    authorization = request.headers.get("authorization", "")
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail={
            "code": "UNAUTHENTICATED",
            "message": "A bearer token is required",
            "request_id": str(uuid4()),
        })
    token = authorization.removeprefix("Bearer ").strip()
    if settings.supabase_jwt_secret:
        try:
            jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                issuer=f"{settings.supabase_url}/auth/v1" if settings.supabase_url else None,
            )
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail={
                "code": "INVALID_TOKEN",
                "message": "The bearer token is invalid or expired",
                "request_id": str(uuid4()),
            }) from exc
    return token


@api_router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, request: Request) -> JobDraft:
    require_bearer(request)
    job_id = str(uuid4())
    return JobDraft(job_id=job_id, version_id=str(uuid4()), title=payload.title)


@api_router.put("/job-versions/{job_version_id}/requirements")
def save_requirements(job_version_id: str, payload: RequirementDraft, request: Request):
    require_bearer(request)
    total_weight = sum(float(item.get("weight", 0)) for item in payload.criteria)
    if payload.criteria and abs(total_weight - 100) > 0.001:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={
            "code": "WEIGHT_VALIDATION_FAILED",
            "message": "Mandatory and preferred requirement weights must total 100",
            "request_id": str(uuid4()),
            "field_errors": {"criteria": "Weights must sum to 100"},
        })
    return {"job_version_id": job_version_id, "criteria": payload.criteria, "status": "draft"}


@api_router.post("/job-versions/{job_version_id}/approve")
def approve_requirements(job_version_id: str, request: Request):
    require_bearer(request)
    return {"job_version_id": job_version_id, "status": "approved"}
