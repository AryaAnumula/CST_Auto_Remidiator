import io

def test_validation_empty_body(client):
    response = client.post("/api/v1/analyze", json={})
    assert response.status_code == 422

def test_validation_size_limit(client):
    # Construct a content larger than 2MB
    large_content = "a" * (2 * 1024 * 1024 + 1)
    response = client.post(
        "/api/v1/analyze",
        json={"file_content": large_content, "file_name": "large.yml"}
    )
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "FILE_TOO_LARGE"

def test_validation_invalid_utf8(client):
    # Write invalid bytes as file upload
    bad_bytes = b"name: \xff\xfe\xfd\xfc"
    files = {"file": ("workflow.yml", io.BytesIO(bad_bytes), "application/x-yaml")}
    response = client.post("/api/v1/analyze", files=files)
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "INVALID_ENCODING"

def test_validation_unsupported_mime(client):
    files = {"file": ("workflow.png", io.BytesIO(b"binarystuff"), "image/png")}
    response = client.post("/api/v1/analyze", files=files)
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "UNSUPPORTED_MEDIA_TYPE"
