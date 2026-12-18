import os, sys, time
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend")); sys.path.insert(0, str(ROOT / "tests"))
import synthetic  # noqa: E402


@pytest.fixture(scope="session")
def world(tmp_path_factory):
    w = synthetic.make_world(tmp_path_factory.mktemp("world"), n_listings=160)
    os.environ.update(w["env"])
    from app.config import settings; settings.cache_clear if hasattr(settings, "cache_clear") else None
    return w


@pytest.fixture(scope="session")
def client(world):
    from fastapi.testclient import TestClient
    from app.main import app, reset_state
    reset_state()
    return TestClient(app)


def wait_job(client, job_id, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = client.get(f"/api/retrain/{job_id}").json()
        if s["state"] != "running": return s
        time.sleep(1.5)
    raise TimeoutError


@pytest.fixture(scope="session")
def trained(world, client):
    csv = world["raw"].iloc[:120].to_csv(index=False).encode("utf-8-sig")
    rep = client.post("/api/upload", files={"file": ("a.csv", csv, "text/csv")}).json()
    assert rep["ok"], rep
    job = client.post("/api/retrain", json={"token": rep["token"]}).json()
    res = wait_job(client, job["id"])
    assert res["state"] == "done", res
    return res
