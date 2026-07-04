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

def test_remediate_json_payload(client):
    response = client.post(
        "/api/v1/remediate",
        json={"file_content": VALID_WORKFLOW, "file_name": "workflow.yml"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "original_yaml" in data
    assert "remediated_yaml" in data
    assert "report" in data
    assert "diff_summary" in data
    assert "mutation_summary" in data
    assert data["download_filename"] == "workflow_remediated.yml"
    
    # Check that remediation actually mutated the file
    remediated = data["remediated_yaml"]
    assert "env:" in remediated
    assert "PULL_REQUEST_TITLE" in remediated
    assert 'echo "PR Title is $PULL_REQUEST_TITLE"' in remediated

def test_remediate_file_upload(client):
    files = {"file": ("workflow.yml", io.BytesIO(VALID_WORKFLOW.encode("utf-8")), "application/x-yaml")}
    response = client.post("/api/v1/remediate", files=files)
    assert response.status_code == 200
    data = response.json()
    assert "remediated_yaml" in data
    assert data["download_filename"] == "workflow_remediated.yml"
