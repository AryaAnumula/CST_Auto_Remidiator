import io

VALID_WORKFLOW = """
name: Test Workflow
on: pull_request
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Print Title
        run: echo "PR Title is ${{ github.event.pull_request.title }}"
"""

def test_pipeline_endpoint(client):
    response = client.post(
        "/api/v1/pipeline",
        json={"file_content": VALID_WORKFLOW, "file_name": "workflow.yml"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["stages"]) == 8
    
    # Assert stages 1-8 fields
    for idx, stage in enumerate(data["stages"], start=1):
        assert stage["stage"] == idx
        assert "name" in stage
        assert stage["status"] in ("COMPLETED", "SKIPPED", "BLOCKED", "FAILED")
        assert "duration_ms" in stage
        assert "logs" in stage
        
    # Check decision and metrics
    assert "decision" in data
    dec = data["decision"]
    assert dec["syntaxState"] == "VALID"
    assert dec["analysisState"] == "REMEDIATE"
    assert dec["transformationState"] == "MUTATIONS_PLANNED"
    assert dec["verificationState"] == "CERTIFIED"
    
    assert "metrics" in data
    met = data["metrics"]
    assert met["linesParsed"] > 0
    assert met["stepsFound"] > 0
    assert met["expressionsFound"] > 0
    assert met["untrustedFound"] > 0
    assert met["mutationsPlanned"] > 0

def test_pipeline_file_upload(client):
    files = {"file": ("workflow.yml", io.BytesIO(VALID_WORKFLOW.encode("utf-8")), "application/x-yaml")}
    response = client.post("/api/v1/pipeline", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
