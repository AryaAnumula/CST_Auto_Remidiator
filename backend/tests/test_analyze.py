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

SAFE_WORKFLOW = """
name: Safe Workflow
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Echo static
        run: echo "hello world"
"""

def test_analyze_json_payload(client):
    response = client.post(
        "/api/v1/analyze",
        json={"file_content": VALID_WORKFLOW, "file_name": "workflow.yml"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["file"] == "workflow.yml"
    assert data["decision"] == "REMEDIATE"
    assert len(data["diagnostics"]) > 0
    
    # Check DiagnosticEntry properties (both snake_case and camelCase)
    diag = data["diagnostics"][0]
    assert diag["job_id"] == "build"
    assert diag["jobId"] == "build"
    assert diag["step"] == 0
    assert diag["stepIndex"] == 0
    assert "start_offset" in diag
    assert "startOffset" in diag
    assert "line" in diag
    assert "column" in diag
    assert diag["line"] > 0
    assert diag["column"] > 0
    assert diag["expressionLength"] > 0
    
    # Check metrics
    metrics = data["metrics"]
    assert metrics["expression_count"] > 0
    assert metrics["expressionCount"] > 0
    assert metrics["untrusted_count"] > 0
    assert metrics["untrustedCount"] > 0

def test_analyze_file_upload(client):
    files = {"file": ("workflow.yml", io.BytesIO(VALID_WORKFLOW.encode("utf-8")), "application/x-yaml")}
    response = client.post("/api/v1/analyze", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["file"] == "workflow.yml"
    assert data["decision"] == "REMEDIATE"

def test_analyze_safe_workflow(client):
    response = client.post(
        "/api/v1/analyze",
        json={"file_content": SAFE_WORKFLOW, "file_name": "safe.yml"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] == "SAFE"
    assert len(data["diagnostics"]) == 0
