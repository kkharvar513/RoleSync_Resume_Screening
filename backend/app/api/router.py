import csv
import hashlib
import io
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from psycopg.types.json import Jsonb

from app.auth import authenticated_user_id
from app.db import connection
from app.document_parser import (
    MAX_UPLOAD_BYTES,
    DocumentParseError,
    extract_document_text,
)

api_router = APIRouter()
MAX_RESUME_BATCH_FILES = 10
MAX_RESUME_BATCH_BYTES = 30 * 1024 * 1024
MAX_RESUME_REQUEST_BYTES = MAX_RESUME_BATCH_BYTES + 1024 * 1024


def _find_requirement_match(resume_text: str, requirement: str) -> re.Match[str] | None:
    return re.search(
        rf"(?<!\w){re.escape(requirement)}(?!\w)",
        resume_text,
        flags=re.IGNORECASE,
    )


def _evidence_source_location(resume_text: str, match_position: int, filename: str) -> str:
    page_or_slide = None
    for location in re.finditer(r"(?m)^(Page|Slide) (\d+)$", resume_text[:match_position]):
        page_or_slide = location
    if page_or_slide:
        return f"{filename}, {page_or_slide.group(1).lower()} {page_or_slide.group(2)}"
    return filename


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)


class JobCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    jd_text: str = Field(min_length=20)


class JobDraft(BaseModel):
    job_id: str
    version_id: str
    title: str
    status: str = "draft"


class Requirement(BaseModel):
    canonical_key: str = Field(min_length=1, max_length=200)
    type: str = Field(default="skill", min_length=1, max_length=50)
    mandatory: bool = False
    weight: float = Field(ge=0, le=100)
    criteria_json: dict = Field(default_factory=dict)


class RequirementDraft(BaseModel):
    criteria: list[Requirement]


class ResumeSubmission(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=20, max_length=100000)
    job_version_id: UUID


class HumanReview(BaseModel):
    decision: Literal["confirmed", "needs_correction", "unknown"]
    corrections: dict = Field(default_factory=dict)
    reviewer_note: str = Field(default="", max_length=2000)


@dataclass(frozen=True)
class ParsedResumeUpload:
    filename: str
    sha256: str
    text: str
    parser: str
    warning: str | None


def _tenant_id(conn, request: Request, user_id: UUID, write_roles: set[str] | None = None) -> UUID:
    memberships = conn.execute(
        """
        SELECT tenant_id, role
        FROM memberships
        WHERE auth_user_id = %s AND active
        ORDER BY created_at
        """,
        (user_id,),
    ).fetchall()
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "MEMBERSHIP_REQUIRED",
                "message": "An active organization membership is required",
            },
        )

    requested_tenant = request.headers.get("x-tenant-id")
    if requested_tenant:
        try:
            tenant_id = UUID(requested_tenant)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"code": "INVALID_TENANT", "message": "X-Tenant-ID must be a UUID"},
            ) from exc
        membership = next((row for row in memberships if row["tenant_id"] == tenant_id), None)
    elif len(memberships) == 1:
        membership = memberships[0]
        tenant_id = membership["tenant_id"]
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "code": "TENANT_REQUIRED",
                "message": "Choose an organization using the X-Tenant-ID header",
            },
        )

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "RESOURCE_NOT_FOUND", "message": "Resource not found"},
        )
    if write_roles and membership["role"] not in write_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "INSUFFICIENT_ROLE", "message": "Your role cannot perform this action"},
        )
    return tenant_id


@api_router.get("/organizations")
def list_organizations(request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT o.id, o.name, m.role
            FROM memberships m
            JOIN organizations o ON o.id = m.tenant_id
            WHERE m.auth_user_id = %s AND m.active
            ORDER BY o.name
            """,
            (user_id,),
        ).fetchall()
    return [
        {"organization_id": str(row["id"]), "name": row["name"], "role": row["role"]}
        for row in rows
    ]


@api_router.post("/organizations", status_code=status.HTTP_201_CREATED)
def create_organization(payload: OrganizationCreate, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        organization = conn.execute(
            "INSERT INTO organizations (name) VALUES (%s) RETURNING id, name",
            (payload.name,),
        ).fetchone()
        conn.execute(
            """
            INSERT INTO memberships (tenant_id, auth_user_id, role)
            VALUES (%s, %s, 'owner')
            """,
            (organization["id"], user_id),
        )
    return {
        "organization_id": str(organization["id"]),
        "name": organization["name"],
        "role": "owner",
    }


@api_router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, request: Request) -> JobDraft:
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        job = conn.execute(
            """
            INSERT INTO jobs (tenant_id, title)
            VALUES (%s, %s)
            RETURNING id
            """,
            (tenant_id, payload.title),
        ).fetchone()
        version = conn.execute(
            """
            INSERT INTO job_versions (tenant_id, job_id, version, jd_text)
            VALUES (%s, %s, 1, %s)
            RETURNING id
            """,
            (tenant_id, job["id"], payload.jd_text),
        ).fetchone()
    return JobDraft(
        job_id=str(job["id"]),
        version_id=str(version["id"]),
        title=payload.title,
    )


@api_router.get("/jobs")
def list_jobs(request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        rows = conn.execute(
            """
            SELECT j.id AS job_id, j.title, j.status, j.created_at,
                   v.id AS version_id, v.version, v.approved_at
            FROM jobs j
            LEFT JOIN LATERAL (
                SELECT id, version, approved_at
                FROM job_versions
                WHERE tenant_id = j.tenant_id AND job_id = j.id
                ORDER BY version DESC
                LIMIT 1
            ) v ON TRUE
            WHERE j.tenant_id = %s
            ORDER BY j.created_at DESC
            """,
            (tenant_id,),
        ).fetchall()
    return [
        {
            "job_id": str(row["job_id"]),
            "version_id": str(row["version_id"]) if row["version_id"] else None,
            "title": row["title"],
            "status": row["status"],
            "version": row["version"],
            "approved": row["approved_at"] is not None,
            "created_at": row["created_at"].isoformat(),
        }
        for row in rows
    ]


@api_router.put("/job-versions/{job_version_id}/requirements")
def save_requirements(job_version_id: UUID, payload: RequirementDraft, request: Request):
    total_weight = sum(item.weight for item in payload.criteria)
    if payload.criteria and abs(total_weight - 100) > 0.001:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "WEIGHT_VALIDATION_FAILED",
                "message": "Requirement weights must total 100",
                "field_errors": {"criteria": "Weights must sum to 100"},
            },
        )

    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        version = conn.execute(
            """
            SELECT id FROM job_versions
            WHERE id = %s AND tenant_id = %s
            """,
            (job_version_id, tenant_id),
        ).fetchone()
        if not version:
            raise HTTPException(status_code=404, detail={"code": "RESOURCE_NOT_FOUND", "message": "Job version not found"})

        conn.execute(
            "DELETE FROM requirements WHERE tenant_id = %s AND job_version_id = %s",
            (tenant_id, job_version_id),
        )
        for item in payload.criteria:
            conn.execute(
                """
                INSERT INTO requirements
                    (tenant_id, job_version_id, type, canonical_key, mandatory, weight, criteria_json)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    tenant_id,
                    job_version_id,
                    item.type,
                    item.canonical_key,
                    item.mandatory,
                    item.weight,
                    Jsonb(item.criteria_json),
                ),
            )
    return {
        "job_version_id": str(job_version_id),
        "criteria": [item.model_dump() for item in payload.criteria],
        "status": "draft",
    }


@api_router.post("/job-versions/{job_version_id}/approve")
def approve_requirements(job_version_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        version = conn.execute(
            """
            UPDATE job_versions
            SET approved_by = %s, approved_at = now(), updated_at = now()
            WHERE id = %s AND tenant_id = %s
            RETURNING job_id
            """,
            (user_id, job_version_id, tenant_id),
        ).fetchone()
        if not version:
            raise HTTPException(status_code=404, detail={"code": "RESOURCE_NOT_FOUND", "message": "Job version not found"})
        conn.execute(
            "UPDATE jobs SET status = 'active', updated_at = now() WHERE id = %s AND tenant_id = %s",
            (version["job_id"], tenant_id),
        )
    return {"job_version_id": str(job_version_id), "status": "approved"}


@api_router.post("/resumes", status_code=status.HTTP_202_ACCEPTED)
def submit_resume(payload: ResumeSubmission, request: Request):
    user_id = authenticated_user_id(request)
    resume_hash = hashlib.sha256(payload.text.encode("utf-8")).hexdigest()
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        version = conn.execute(
            """
            SELECT id FROM job_versions
            WHERE id = %s AND tenant_id = %s AND approved_at IS NOT NULL
            """,
            (payload.job_version_id, tenant_id),
        ).fetchone()
        if not version:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "APPROVED_JOB_VERSION_NOT_FOUND",
                    "message": "An approved job version was not found",
                },
            )

        document = conn.execute(
            """
            INSERT INTO resume_documents
                (tenant_id, job_version_id, original_filename, sha256, extracted_text, status)
            VALUES (%s, %s, %s, %s, %s, 'needs_review')
            RETURNING id, created_at
            """,
            (tenant_id, payload.job_version_id, payload.filename, resume_hash, payload.text),
        ).fetchone()
        extraction = conn.execute(
            """
            INSERT INTO extraction_jobs
                (tenant_id, resume_document_id, status, parser_name, started_at, completed_at)
            VALUES (%s, %s, 'needs_review', 'plain_text_submission', now(), now())
            RETURNING id
            """,
            (tenant_id, document["id"]),
        ).fetchone()

    return {
        "candidate_id": str(document["id"]),
        "document_id": str(document["id"]),
        "extraction_job_id": str(extraction["id"]),
        "status": "accepted",
        "next_step": "human_review",
    }


@api_router.post("/resumes/upload")
def upload_resumes(
    request: Request,
    job_version_id: UUID = Form(...),
    files: list[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail={"code": "FILES_REQUIRED", "message": "Select at least one resume."})
    if len(files) > MAX_RESUME_BATCH_FILES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "TOO_MANY_FILES", "message": "Upload up to 10 resumes per batch."},
        )
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_RESUME_REQUEST_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "BATCH_TOO_LARGE", "message": "The total upload must be 30 MB or smaller."},
        )

    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        version = conn.execute(
            """
            SELECT id FROM job_versions
            WHERE id = %s AND tenant_id = %s AND approved_at IS NOT NULL
            """,
            (job_version_id, tenant_id),
        ).fetchone()
    if not version:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "APPROVED_JOB_VERSION_NOT_FOUND",
                "message": "Choose an approved job before uploading resumes.",
            },
        )

    total_bytes = 0
    parsed_files: list[ParsedResumeUpload] = []
    rejected: list[dict[str, str]] = []
    for upload in files:
        filename = PurePosixPath((upload.filename or "").replace("\\", "/")).name.strip()[:255]
        filename = "".join(character for character in filename if character.isprintable()).strip()
        if not filename:
            filename = "resume"

        try:
            content = upload.file.read(MAX_UPLOAD_BYTES + 1)
        except OSError as exc:
            raise HTTPException(
                status_code=400,
                detail={"code": "UPLOAD_READ_FAILED", "message": "A selected file could not be read."},
            ) from exc

        total_bytes += len(content)
        if total_bytes > MAX_RESUME_BATCH_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"code": "BATCH_TOO_LARGE", "message": "The total upload must be 30 MB or smaller."},
            )

        digest = hashlib.sha256(content).hexdigest()
        try:
            parsed = extract_document_text(filename, content)
        except DocumentParseError as exc:
            rejected.append({"filename": filename, "code": exc.code, "message": str(exc)})
            continue

        parsed_files.append(
            ParsedResumeUpload(
                filename=filename,
                sha256=digest,
                text=parsed.text,
                parser=parsed.parser,
                warning=parsed.warning,
            )
        )

    accepted: list[dict[str, str | None]] = []
    if parsed_files:
        with connection() as conn:
            tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
            version = conn.execute(
                """
                SELECT id FROM job_versions
                WHERE id = %s AND tenant_id = %s AND approved_at IS NOT NULL
                """,
                (job_version_id, tenant_id),
            ).fetchone()
            if not version:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "APPROVED_JOB_VERSION_NOT_FOUND",
                        "message": "The selected job is no longer approved.",
                    },
                )

            for item in parsed_files:
                existing = conn.execute(
                    """
                    SELECT id FROM resume_documents
                    WHERE tenant_id = %s AND job_version_id = %s AND sha256 = %s
                      AND status <> 'deleted'
                    LIMIT 1
                    """,
                    (tenant_id, job_version_id, item.sha256),
                ).fetchone()
                if existing:
                    rejected.append(
                        {
                            "filename": item.filename,
                            "code": "DUPLICATE_RESUME",
                            "message": "This resume has already been uploaded for the selected job.",
                        }
                    )
                    continue

                document = conn.execute(
                    """
                    INSERT INTO resume_documents
                        (tenant_id, job_version_id, original_filename, sha256, extracted_text, status)
                    VALUES (%s, %s, %s, %s, %s, 'needs_review')
                    RETURNING id
                    """,
                    (tenant_id, job_version_id, item.filename, item.sha256, item.text),
                ).fetchone()
                extraction = conn.execute(
                    """
                    INSERT INTO extraction_jobs
                        (tenant_id, resume_document_id, status, parser_name, started_at, completed_at)
                    VALUES (%s, %s, 'completed', %s, now(), now())
                    RETURNING id
                    """,
                    (tenant_id, document["id"], item.parser),
                ).fetchone()
                accepted.append(
                    {
                        "candidate_id": str(document["id"]),
                        "extraction_job_id": str(extraction["id"]),
                        "filename": item.filename,
                        "status": "needs_review",
                        "parser": item.parser,
                        "warning": item.warning,
                    }
                )

    return {"job_version_id": str(job_version_id), "accepted": accepted, "rejected": rejected}


@api_router.get("/processing")
def processing_status(request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        active = conn.execute(
            """
            SELECT id, status
            FROM extraction_jobs
            WHERE tenant_id = %s AND status IN ('queued', 'running')
            ORDER BY created_at
            """,
            (tenant_id,),
        ).fetchall()
        completed = conn.execute(
            """
            SELECT resume_document_id AS candidate_id, status
            FROM extraction_jobs
            WHERE tenant_id = %s AND status IN ('needs_review', 'completed', 'failed')
            ORDER BY created_at DESC
            """,
            (tenant_id,),
        ).fetchall()
    return {
        "active": [{"job_id": str(row["id"]), "status": row["status"]} for row in active],
        "completed": [
            {"candidate_id": str(row["candidate_id"]), "status": row["status"]}
            for row in completed
        ],
    }


@api_router.get("/candidates")
def list_candidates(request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        rows = conn.execute(
            """
            SELECT d.id, d.job_version_id, d.original_filename, d.status, d.created_at,
                   e.parser_name
            FROM resume_documents d
            LEFT JOIN LATERAL (
                SELECT parser_name
                FROM extraction_jobs
                WHERE tenant_id = d.tenant_id AND resume_document_id = d.id
                ORDER BY created_at DESC
                LIMIT 1
            ) e ON TRUE
            WHERE d.tenant_id = %s AND d.status <> 'deleted'
            ORDER BY d.created_at DESC
            """,
            (tenant_id,),
        ).fetchall()
    return [
        {
            "candidate_id": str(row["id"]),
            "document_id": str(row["id"]),
            "job_version_id": str(row["job_version_id"]),
            "filename": row["original_filename"],
            "status": row["status"],
            "parser": row["parser_name"],
            "submitted_at": row["created_at"].isoformat(),
        }
        for row in rows
    ]


@api_router.post("/job-versions/{job_version_id}/screen/{candidate_id}")
def screen_candidate(job_version_id: UUID, candidate_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        candidate = conn.execute(
            """
            SELECT id, original_filename, extracted_text
            FROM resume_documents
            WHERE id = %s AND tenant_id = %s AND job_version_id = %s
              AND status <> 'deleted'
            """,
            (candidate_id, tenant_id, job_version_id),
        ).fetchone()
        if not candidate:
            raise HTTPException(status_code=404, detail={"code": "CANDIDATE_NOT_FOUND", "message": "Candidate not found"})

        requirements = conn.execute(
            """
            SELECT r.canonical_key, r.weight
            FROM requirements r
            JOIN job_versions v ON v.id = r.job_version_id AND v.tenant_id = r.tenant_id
            WHERE r.tenant_id = %s AND r.job_version_id = %s AND v.approved_at IS NOT NULL
            ORDER BY r.canonical_key
            """,
            (tenant_id, job_version_id),
        ).fetchall()
        if not requirements:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "REQUIREMENTS_NOT_APPROVED",
                    "message": "Approve job requirements before screening candidates",
                },
            )

        resume_text = candidate["extracted_text"]
        evidence = []
        total_weight = sum(float(row["weight"]) for row in requirements)
        supported_weight = 0.0
        conn.execute(
            "DELETE FROM evidence_items WHERE tenant_id = %s AND resume_document_id = %s",
            (tenant_id, candidate_id),
        )
        for requirement in requirements:
            key = requirement["canonical_key"]
            match = _find_requirement_match(resume_text, key)
            supported = match is not None
            weight = float(requirement["weight"])
            if supported:
                supported_weight += weight
                start = max(0, match.start() - 80)
                end = min(len(resume_text), match.end() + 80)
                quote = resume_text[start:end].strip()
            else:
                quote = "No explicit evidence found."
            item = {
                "criterion": key,
                "status": "supported" if supported else "unknown",
                "evidence": quote,
                "source": (
                    _evidence_source_location(resume_text, match.start(), candidate["original_filename"])
                    if match
                    else candidate["original_filename"]
                ),
            }
            evidence.append(item)
            conn.execute(
                """
                INSERT INTO evidence_items
                    (tenant_id, resume_document_id, criterion_key, status, evidence_text, source_location)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (tenant_id, candidate_id, key, item["status"], quote, item["source"]),
            )

        score = round((supported_weight / total_weight) * 100, 1) if total_weight else 0.0
        conn.execute(
            """
            INSERT INTO candidate_matches
                (tenant_id, job_version_id, resume_document_id, score, result_status)
            VALUES (%s, %s, %s, %s, 'human_review_required')
            ON CONFLICT (tenant_id, job_version_id, resume_document_id)
            DO UPDATE SET score = EXCLUDED.score, result_status = EXCLUDED.result_status, created_at = now()
            """,
            (tenant_id, job_version_id, candidate_id, score),
        )
        conn.execute(
            "UPDATE resume_documents SET status = 'needs_review' WHERE id = %s AND tenant_id = %s",
            (candidate_id, tenant_id),
        )

    return {
        "candidate_id": str(candidate_id),
        "job_version_id": str(job_version_id),
        "score": score,
        "decision": "human_review_required",
        "evidence": evidence,
    }


@api_router.get("/job-versions/{job_version_id}/screen")
def screen_results(job_version_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        rows = conn.execute(
            """
            SELECT m.resume_document_id AS candidate_id, m.score, m.result_status,
                   d.original_filename
            FROM candidate_matches m
            JOIN resume_documents d
              ON d.id = m.resume_document_id AND d.tenant_id = m.tenant_id
            WHERE m.tenant_id = %s AND m.job_version_id = %s
            ORDER BY m.score DESC, d.created_at
            """,
            (tenant_id, job_version_id),
        ).fetchall()
        results = []
        for row in rows:
            evidence_rows = conn.execute(
                """
                SELECT criterion_key, status, evidence_text, source_location
                FROM evidence_items
                WHERE tenant_id = %s AND resume_document_id = %s
                ORDER BY criterion_key
                """,
                (tenant_id, row["candidate_id"]),
            ).fetchall()
            results.append(
                {
                    "candidate_id": str(row["candidate_id"]),
                    "filename": row["original_filename"],
                    "score": float(row["score"]),
                    "decision": row["result_status"],
                    "evidence": [
                        {
                            "criterion": item["criterion_key"],
                            "status": item["status"],
                            "evidence": item["evidence_text"],
                            "source": item["source_location"],
                        }
                        for item in evidence_rows
                    ],
                }
            )
    return results


@api_router.post("/candidates/{candidate_id}/reviews")
def save_review(candidate_id: UUID, payload: HumanReview, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter", "reviewer"})
        candidate = conn.execute(
            """
            SELECT id FROM resume_documents
            WHERE id = %s AND tenant_id = %s AND status <> 'deleted'
            """,
            (candidate_id, tenant_id),
        ).fetchone()
        if not candidate:
            raise HTTPException(status_code=404, detail={"code": "CANDIDATE_NOT_FOUND", "message": "Candidate not found"})

        review = payload.model_dump()
        conn.execute(
            """
            INSERT INTO human_reviews
                (tenant_id, resume_document_id, reviewer_id, decision, corrections, reviewer_note)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                tenant_id,
                candidate_id,
                user_id,
                payload.decision,
                Jsonb(payload.corrections),
                payload.reviewer_note,
            ),
        )
        document_status = "reviewed" if payload.decision == "confirmed" else "needs_review"
        conn.execute(
            "UPDATE resume_documents SET status = %s WHERE id = %s AND tenant_id = %s",
            (document_status, candidate_id, tenant_id),
        )
    return {"candidate_id": str(candidate_id), "status": document_status, "review": review}


@api_router.get("/candidates/{candidate_id}/reviews")
def get_review(candidate_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        candidate = conn.execute(
            """
            SELECT id FROM resume_documents
            WHERE id = %s AND tenant_id = %s AND status <> 'deleted'
            """,
            (candidate_id, tenant_id),
        ).fetchone()
        if not candidate:
            raise HTTPException(status_code=404, detail={"code": "CANDIDATE_NOT_FOUND", "message": "Candidate not found"})
        row = conn.execute(
            """
            SELECT decision, corrections, reviewer_note, created_at
            FROM human_reviews
            WHERE tenant_id = %s AND resume_document_id = %s
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (tenant_id, candidate_id),
        ).fetchone()
    if not row:
        return {"candidate_id": str(candidate_id), "status": "pending"}
    return {
        "candidate_id": str(candidate_id),
        "decision": row["decision"],
        "corrections": row["corrections"],
        "reviewer_note": row["reviewer_note"],
        "created_at": row["created_at"].isoformat(),
    }


@api_router.get("/job-versions/{job_version_id}/export")
def export_csv(job_version_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["candidate_id", "filename", "status", "score"])
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id)
        rows = conn.execute(
            """
            SELECT d.id, d.original_filename, d.status, m.score
            FROM resume_documents d
            LEFT JOIN candidate_matches m
              ON m.resume_document_id = d.id
             AND m.tenant_id = d.tenant_id
             AND m.job_version_id = d.job_version_id
            WHERE d.tenant_id = %s AND d.job_version_id = %s
              AND d.status <> 'deleted'
            ORDER BY d.created_at
            """,
            (tenant_id, job_version_id),
        ).fetchall()
    for row in rows:
        writer.writerow(
            [
                str(row["id"]),
                row["original_filename"],
                row["status"],
                row["score"] if row["score"] is not None else "",
            ]
        )
    return PlainTextResponse(
        output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="rolesync-{job_version_id}.csv"'},
    )


@api_router.delete("/candidates/{candidate_id}")
def delete_candidate(candidate_id: UUID, request: Request):
    user_id = authenticated_user_id(request)
    with connection() as conn:
        tenant_id = _tenant_id(conn, request, user_id, {"owner", "recruiter"})
        deleted = conn.execute(
            """
            DELETE FROM resume_documents
            WHERE id = %s AND tenant_id = %s
            RETURNING id
            """,
            (candidate_id, tenant_id),
        ).fetchone()
        if not deleted:
            raise HTTPException(status_code=404, detail={"code": "CANDIDATE_NOT_FOUND", "message": "Candidate not found"})
    return {"candidate_id": str(candidate_id), "status": "deleted"}
