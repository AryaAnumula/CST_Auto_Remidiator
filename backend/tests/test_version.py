def test_version_endpoint(client):
    response = client.get("/api/v1/version")
    assert response.status_code == 200
    data = response.json()
    assert "compilerVersion" in data
    assert "apiVersion" in data
    assert data["supportedStages"] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert data["supportedFormats"] == ["yaml"]
    assert data["verification"] is True
