from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_dashboard():
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    payload = response.json()
    assert "energy_kwh" in payload
    assert "sustainability" in payload

def test_login_validation():
    response = client.post("/api/auth/login", json={"username": "", "password": ""})
    assert response.status_code == 400

def test_invalid_horizon():
    response = client.get("/api/forecast/year")
    assert response.status_code == 400

def test_csv_upload_duplicate_and_invalid_validation():
    client.post("/api/reset")
    csv_bytes = (
        b"timestamp,factory_name,machine_name,energy_kwh,water_liters,production_units\n"
        b"2026-12-17T10:00:00,Test Factory,Test Machine,100,20,50\n"
    )
    first = client.post("/api/upload", files={"file": ("one.csv", csv_bytes, "text/csv")})
    assert first.status_code == 200
    assert first.json()["records_imported"] == 1

    duplicate = client.post("/api/upload", files={"file": ("renamed.csv", csv_bytes, "text/csv")})
    assert duplicate.status_code == 409
    assert "already been uploaded" in duplicate.json()["detail"]

    invalid = client.post("/api/upload", files={
        "file": ("invalid.csv", b"timestamp,factory_name\n2026-12-17T10:00:00,Test\n", "text/csv")
    })
    assert invalid.status_code == 400

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["records"] == 1
    assert dashboard["factories"] == 1

def test_simultaneous_duplicate_upload_only_one_success():
    client.post("/api/reset")
    csv_bytes = (
        b"timestamp,factory_name,machine_name,energy_kwh\n"
        b"2026-12-17T11:00:00,Concurrent Factory,Concurrent Machine,75\n"
    )
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(client.post, "/api/upload",
                        files={"file": ("same.csv", csv_bytes, "text/csv")})
            for _ in range(2)
        ]
        responses = [future.result() for future in futures]
    statuses = sorted(response.status_code for response in responses)
    assert 200 in statuses
    assert 409 in statuses
