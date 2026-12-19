from uuid import UUID

from fastapi.testclient import TestClient

from app.api import router
from app.api.router import _evidence_source_location, _find_requirement_match
from app.config import Settings
from app.main import app

client = TestClient(app)
USER_ID = UUID("ce64648e-f15f-42ee-9d6c-7772d2040011")
TENANT_ID = UUID("4e00e8dd-17b2-4c48-b337-bcf52c05ef9f")
JOB_ID = UUID("62217f5a-131d-4c48-9e08-712e7a5ecea5")
VERSION_ID = UUID("b1b097eb-05d4-483c-a53c-f8fc47e2dcfd")
CANDIDATE_ID = UUID("c12d7150-89ad-49f7-81e2-69686d1e53fc")
EXTRACTION_ID = UUID("d03458be-c0d2-48aa-b768-a501e38141e6")


class FakeResult:
    def __init__(self, rows=None):
        self.rows = rows or []

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, results):
        self.results = iter(results)
        self.queries = []

    def execute(self, query, params=()):
        self.queries.append((query, params))
        return FakeResult(next(self.results, []))


class FakeConnectionContext:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, *_):
        return False


def use_fake_database(monkeypatch, results):
    fake_connection = FakeConnection(results)
    monkeypatch.setattr(router, "connection", lambda: FakeConnectionContext(fake_connection))
    monkeypatch.setattr(router, "authenticated_user_id", lambda _request: USER_ID)
    return fake_connection


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_allowed_origins_parses_comma_separated_origins():
    settings = Settings(allowed_origin="http://localhost:3000, https://rolesync.example")
    assert settings.allowed_origins == ["http://localhost:3000", "https://rolesync.example"]


def test_cors_allows_project_production_and_preview_domains():
    origins = [
        "https://rolesyncresumescreening.vercel.app",
        "https://rolesyncresumescreening-5lsgjyoy2-kkharvar513s-projects.vercel.app",
    ]

    for origin in origins:
        response = client.options(
            "/api/v1/resumes/upload",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin

    rejected_origin = "https://rolesyncresumescreening.evil.example.com"
    response = client.options(
        "/api/v1/resumes/upload",
        headers={
            "Origin": rejected_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_create_job_requires_bearer():
    response = client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Analyst",
            "jd_text": "Own analytics products and communicate findings to stakeholders.",
        },
    )
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "UNAUTHENTICATED"


def test_resume_upload_requires_bearer():
    response = client.post(
        "/api/v1/resumes/upload",
        data={"job_version_id": str(VERSION_ID)},
        files=[("files", ("resume.txt", b"Python and SQL analytics experience", "text/plain"))],
    )

    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "UNAUTHENTICATED"


def test_uploads_multiple_resume_files_and_reports_unsupported_types(monkeypatch):
    db = use_fake_database(
        monkeypatch,
        [
            [{"tenant_id": TENANT_ID, "role": "recruiter"}],
            [{"id": VERSION_ID}],
            [{"tenant_id": TENANT_ID, "role": "recruiter"}],
            [{"id": VERSION_ID}],
            [],
            [{"id": CANDIDATE_ID}],
            [{"id": EXTRACTION_ID}],
        ],
    )

    response = client.post(
        "/api/v1/resumes/upload",
        data={"job_version_id": str(VERSION_ID)},
        files=[
            ("files", ("candidate.txt", b"Experienced in Python and SQL analytics.", "text/plain")),
            ("files", ("candidate.doc", b"Legacy Word file", "application/msword")),
        ],
        headers={"Authorization": "Bearer test-token"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["accepted"] == [
        {
            "candidate_id": str(CANDIDATE_ID),
            "extraction_job_id": str(EXTRACTION_ID),
            "filename": "candidate.txt",
            "status": "needs_review",
            "parser": "plain_text",
            "warning": None,
        }
    ]
    assert payload["rejected"][0]["code"] == "UNSUPPORTED_FILE_TYPE"
    assert db.queries[5][1][0:2] == (TENANT_ID, VERSION_ID)
    assert db.queries[5][1][4] == "Experienced in Python and SQL analytics."


def test_requirement_matching_does_not_accept_substrings():
    assert _find_requirement_match("chair and machine learning", "AI") is None
    assert _find_requirement_match("Experienced with Python and SQL", "sql") is not None


def test_evidence_source_includes_pdf_page():
    resume_text = "Page 1\nPython and SQL analytics"
    match = _find_requirement_match(resume_text, "SQL")

    assert match is not None
    assert _evidence_source_location(resume_text, match.start(), "resume.pdf") == "resume.pdf, page 1"


def test_create_job_persists_with_authenticated_tenant(monkeypatch):
    db = use_fake_database(
        monkeypatch,
        [
            [{"tenant_id": TENANT_ID, "role": "recruiter"}],
            [{"id": JOB_ID}],
            [{"id": VERSION_ID}],
        ],
    )

    response = client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Analyst",
            "jd_text": "Own analytics products and communicate findings to stakeholders.",
        },
        headers={"Authorization": "Bearer test-token"},
    )

    assert response.status_code == 201
    assert response.json()["job_id"] == str(JOB_ID)
    assert response.json()["version_id"] == str(VERSION_ID)
    assert db.queries[1][1] == (TENANT_ID, "Senior Data Analyst")
    assert db.queries[2][1] == (
        TENANT_ID,
        JOB_ID,
        "Own analytics products and communicate findings to stakeholders.",
    )


def test_create_job_rejects_users_without_membership(monkeypatch):
    use_fake_database(monkeypatch, [[]])
    response = client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Analyst",
            "jd_text": "Own analytics products and communicate findings to stakeholders.",
        },
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "MEMBERSHIP_REQUIRED"


def test_organization_creation_assigns_creator_as_owner(monkeypatch):
    db = use_fake_database(
        monkeypatch,
        [[{"id": TENANT_ID, "name": "Northstar"}], []],
    )
    response = client.post(
        "/api/v1/organizations",
        json={"name": "Northstar"},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 201
    assert response.json() == {
        "organization_id": str(TENANT_ID),
        "name": "Northstar",
        "role": "owner",
    }
    assert db.queries[1][1] == (TENANT_ID, USER_ID)


def test_requirement_weights_must_total_100():
    response = client.put(
        f"/api/v1/job-versions/{VERSION_ID}/requirements",
        json={
            "criteria": [
                {"canonical_key": "python", "weight": 40},
                {"canonical_key": "sql", "weight": 40},
            ]
        },
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "WEIGHT_VALIDATION_FAILED"


def test_requirement_weights_are_saved_for_tenant(monkeypatch):
    db = use_fake_database(
        monkeypatch,
        [
            [{"tenant_id": TENANT_ID, "role": "owner"}],
            [{"id": VERSION_ID}],
            [],
            [],
            [],
        ],
    )
    response = client.put(
        f"/api/v1/job-versions/{VERSION_ID}/requirements",
        json={
            "criteria": [
                {"canonical_key": "python", "weight": 60},
                {"canonical_key": "sql", "weight": 40},
            ]
        },
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "draft"
    inserts = [query for query in db.queries if "INSERT INTO requirements" in query[0]]
    assert len(inserts) == 2
    assert all(query[1][0:2] == (TENANT_ID, VERSION_ID) for query in inserts)


def test_screening_persists_evidence_and_requires_human_review(monkeypatch):
    candidate_id = UUID("52290a97-b04f-4bb3-aeeb-6609a6fd083a")
    db = use_fake_database(
        monkeypatch,
        [
            [{"tenant_id": TENANT_ID, "role": "recruiter"}],
            [
                {
                    "id": candidate_id,
                    "original_filename": "candidate.txt",
                    "extracted_text": "Experienced in Python development and data reporting.",
                }
            ],
            [
                {"canonical_key": "Python", "weight": 60},
                {"canonical_key": "SQL", "weight": 40},
            ],
            [],
            [],
            [],
            [],
            [],
        ],
    )
    response = client.post(
        f"/api/v1/job-versions/{VERSION_ID}/screen/{candidate_id}",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
    assert response.json()["score"] == 60.0
    assert response.json()["decision"] == "human_review_required"
    assert [item["status"] for item in response.json()["evidence"]] == ["supported", "unknown"]
    assert sum("INSERT INTO evidence_items" in query for query, _ in db.queries) == 2
