from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_job_requires_bearer():
    response = client.post("/api/v1/jobs", json={
        "title": "Senior Data Analyst",
        "jd_text": "Own analytics products and communicate findings to stakeholders.",
    })
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "UNAUTHENTICATED"


def test_create_job_accepts_bearer():
    response = client.post(
        "/api/v1/jobs",
        json={
            "title": "Senior Data Analyst",
            "jd_text": "Own analytics products and communicate findings to stakeholders.",
        },
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 201
    assert response.json()["status"] == "draft"


def test_requirement_weights_must_total_100():
    response = client.put(
        "/api/v1/job-versions/version-1/requirements",
        json={"criteria": [
            {"canonical_key": "python", "weight": 40},
            {"canonical_key": "sql", "weight": 40},
        ]},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "WEIGHT_VALIDATION_FAILED"


def test_requirement_weights_accept_valid_total():
    response = client.put(
        "/api/v1/job-versions/version-1/requirements",
        json={"criteria": [
            {"canonical_key": "python", "weight": 60},
            {"canonical_key": "sql", "weight": 40},
        ]},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
