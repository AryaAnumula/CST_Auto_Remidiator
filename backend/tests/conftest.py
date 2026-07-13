import sys
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Resolve paths
backend_dir = Path(__file__).resolve().parents[1]
workspace_src = Path(__file__).resolve().parents[2] / "src"

if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

if str(workspace_src) not in sys.path:
    sys.path.insert(0, str(workspace_src))

from app.main import app

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c
