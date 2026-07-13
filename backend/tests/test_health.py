def test_health_endpoint(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "compilerVersion" in data
    assert "apiVersion" in data
    assert "uptimeSeconds" in data
    assert data["stages"] == 8
    assert data["verificationEnabled"] is True
    assert data["mode"] == "production"
