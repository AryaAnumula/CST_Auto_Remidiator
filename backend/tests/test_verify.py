import io

ORIGINAL_YAML = """
name: Test Workflow
on: pull_request
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Print Title
        run: echo "PR Title is ${{ github.event.pull_request.title }}"
"""

REMEDIATED_YAML = """
name: Test Workflow
on: pull_request
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Print Title
        env:
          PULL_REQUEST_TITLE: ${{ github.event.pull_request.title }}
        run: echo "PR Title is $PULL_REQUEST_TITLE"
"""

def test_verify_endpoint_success(client):
    response = client.post(
        "/api/v1/verify",
        json={"original_yaml": ORIGINAL_YAML, "remediated_yaml": REMEDIATED_YAML}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] in ("PASS", "WARNING")
    assert "findings" in data
    assert "invariantResults" in data
    assert "stats" in data
    assert "summary" in data
    
    # Check camelCase keys in stats
    stats = data["stats"]
    assert "totalInvariantsChecked" in stats
    assert "passedInvariants" in stats
    assert "failedInvariants" in stats
    assert "executionTimeMs" in stats

def test_verify_file_upload(client):
    files = {
        "original_file": ("original.yml", io.BytesIO(ORIGINAL_YAML.encode("utf-8")), "application/x-yaml"),
        "remediated_file": ("remediated.yml", io.BytesIO(REMEDIATED_YAML.encode("utf-8")), "application/x-yaml")
    }
    response = client.post("/api/v1/verify", files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["decision"] in ("PASS", "WARNING")

def test_verify_endpoint_invalid_syntax(client):
    response = client.post(
        "/api/v1/verify",
        json={"original_yaml": ORIGINAL_YAML, "remediated_yaml": "invalid: yaml: : : : foo"}
    )
    assert response.status_code == 400
    data = response.json()
    assert data["code"] == "PARSER_FAILURE"
