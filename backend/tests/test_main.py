from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "PropertyDoc AI Backend",
    }


def test_api_routes_are_registered():
    routes = {route.path for route in app.routes}

    assert "/api/documents" in routes
    assert "/api/reviews" in routes
    assert "/api/audit" in routes
    assert "/api/templates" in routes


def test_protected_api_requires_authentication():
    response = client.get("/api/documents")

    assert response.status_code == 401
    assert response.json() == {"detail": "Missing access token"}


def test_api_connectivity_with_allowed_origin():
    response = client.get(
        "/api/documents",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_allows_local_frontend_origins():
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.options(
            "/health",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )

        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin
