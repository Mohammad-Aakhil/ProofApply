"""API tests with FastAPI's TestClient, demo model, temp folders."""
import json
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import load_settings
from app.main import create_app
from tests.conftest import read_sample


@pytest.fixture
def client(tmp_path):
    settings = replace(load_settings(), demo_mode=True, embeddings="keyword",
                       data_dir=tmp_path / "data", output_dir=tmp_path / "output")
    with TestClient(create_app(settings)) as c:
        yield c


def wait_for(client, run_id, status, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        snap = client.get(f"/api/runs/{run_id}").json()
        if snap["run"]["status"] == status:
            return snap
        time.sleep(0.05)
    raise AssertionError(f"run never reached {status}: {snap['run']}")


def test_config_and_samples(client):
    assert client.get("/api/config").json()["demo_mode"] is True
    assert [s["id"] for s in client.get("/api/samples").json()] == ["fit", "stretch", "nofit"]


def test_full_run_with_events_resume_history_download(client):
    run_id = client.post("/api/runs", json={"jd_text": read_sample("jd_backend_fit.txt")}).json()["run_id"]

    with client.stream("GET", f"/api/runs/{run_id}/events") as resp:
        events = [json.loads(line[6:]) for line in resp.iter_lines() if line.startswith("data: ")]
    steps = [e["step"] for e in events if e["type"] == "step_end"]
    # the demo's false claim is caught, so write_draft and check_claims each run twice
    assert steps == ["read_jd", "check_rules", "find_evidence", "write_draft", "check_claims", "write_draft", "check_claims"]
    assert events[-1]["type"] == "paused" and events[-1]["payload"]["kind"] == "review"

    snap = wait_for(client, run_id, "paused")
    assert snap["pending"]["kind"] == "review"
    assert client.post(f"/api/runs/{run_id}/resume", json={"action": "approve"}).status_code == 202
    wait_for(client, run_id, "saved")

    row = client.get("/api/history").json()[0]
    assert row["run_id"] == run_id and row["company"] == "Northwind Analytics" and row["verdict"] == "fit"
    md = client.get(f"/api/runs/{run_id}/download/md")
    assert md.status_code == 200 and "Experience highlights" in md.text
    assert client.get(f"/api/runs/{run_id}/download/docx").status_code == 200


def test_no_fit_pause_and_stop(client):
    run_id = client.post("/api/runs", json={"jd_text": read_sample("jd_ml_nofit.txt")}).json()["run_id"]
    snap = wait_for(client, run_id, "paused")
    assert snap["pending"]["kind"] == "no_fit"
    assert client.post(f"/api/runs/{run_id}/resume", json={"action": "approve"}).status_code == 422
    client.post(f"/api/runs/{run_id}/resume", json={"continue": False})
    wait_for(client, run_id, "stopped")


def test_bad_requests(client):
    assert client.post("/api/runs", json={"jd_text": "too short"}).status_code == 422
    assert client.get("/api/runs/nope").status_code == 404
    run_id = client.post("/api/runs", json={"jd_text": read_sample("jd_backend_fit.txt")}).json()["run_id"]
    wait_for(client, run_id, "paused")
    client.post(f"/api/runs/{run_id}/resume", json={"action": "approve"})
    wait_for(client, run_id, "saved")
    assert client.post(f"/api/runs/{run_id}/resume", json={"action": "approve"}).status_code == 409
