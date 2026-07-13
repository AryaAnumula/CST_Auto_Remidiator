from app.core.exceptions import CSTAPIException
from app.main import app

def test_custom_exception_handler(client):
    # We will trigger a validation error or custom error on post
    # Let's post empty files or invalid payload to verify error handling
    response = client.post(
        "/api/v1/analyze",
        json={"file_content": "", "file_name": "workflow.yml"}
    )
    assert response.status_code == 400
    data = response.json()
    assert "message" in data
    assert data["code"] == "EMPTY_PAYLOAD"
    assert "details" in data

def test_pydantic_validation_error_handler(client):
    # Post missing required fields in JSON payload to trigger 422
    response = client.post(
        "/api/v1/analyze",
        json={"file_name": "workflow.yml"}  # missing file_content
    )
    assert response.status_code == 422
    data = response.json()
    assert data["code"] == "VALIDATION_ERROR"
    assert len(data["details"]) > 0
