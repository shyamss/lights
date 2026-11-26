import pytest
from fastapi.testclient import TestClient

from lightsd.api import create_app
from lightsd.audio import NullAudio, source_from_spec
from lightsd.config import Config
from lightsd.engine import Engine
from lightsd.library import Library

from .test_core import GOOD, FakeSerial

TOKEN = "test-token"
H = {"Authorization": f"Bearer {TOKEN}"}


@pytest.fixture
def client(tmp_path):
    cfg = Config(serial_port=None, data_dir=str(tmp_path), crossfade_s=0)
    lib = Library(cfg.animations_dir)
    fake = FakeSerial()
    eng = Engine(cfg, lib, NullAudio(), serial_factory=lambda: fake,
                 audio_factory=lambda spec: source_from_spec(cfg, spec))
    eng.start(restore=False)
    try:
        yield TestClient(create_app(eng, lib, TOKEN))
    finally:
        eng.stop()


def test_auth_required(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.get("/api/status", headers=H).status_code == 200


def test_upload_activate_params_flow(client):
    r = client.post("/api/animations", headers=H, json={"code": GOOD, "activate": True})
    body = r.json()
    assert r.status_code == 200 and body["ok"] and body["saved"] and body["activated"], body
    assert body["name"] == "good"

    names = [a["name"] for a in client.get("/api/animations", headers=H).json()]
    assert names == ["good"]
    assert client.get("/api/status", headers=H).json()["active"] == "good"

    r = client.patch("/api/params", headers=H, json={"speed": 2})
    assert r.status_code == 200 and r.json()["speed"] == 2.0
    assert client.patch("/api/params", headers=H, json={"nope": 1}).status_code == 422

    assert client.delete("/api/animations/good", headers=H).status_code == 409  # active
    assert client.post("/api/stop", headers=H).json() == {"active": None}
    assert client.delete("/api/animations/good", headers=H).status_code == 200


def test_bad_code_is_rejected_not_saved(client):
    r = client.post("/api/animations", headers=H,
                    json={"name": "evil", "code": "import os\ndef render(t, dt, n, sdk, params):\n    return []\n"})
    body = r.json()
    assert not body["ok"] and not body["saved"]
    assert client.get("/api/animations", headers=H).json() == []


def test_bad_name_and_fallback_mode(client):
    r = client.post("/api/animations", headers=H, json={"name": "../x", "code": GOOD})
    assert r.status_code == 422
    assert client.post("/api/fallback", headers=H, json={"mode": "disco"}).status_code == 422
    assert client.post("/api/fallback", headers=H, json={"mode": "rainbow"}).json() == {"fallback": "rainbow"}


def test_audio_upload_and_switch(client):
    assert client.get("/api/audio", headers=H).json()["files"] == []
    assert client.put("/api/audio/files/..%2Fevil.mp3", headers=H, content=b"x").status_code in (404, 422)
    assert client.put("/api/audio/files/evil.sh", headers=H, content=b"x").status_code == 422
    r = client.put("/api/audio/files/song.mp3", headers=H, content=b"not really mp3")
    assert r.status_code == 200 and r.json()["bytes"] == 14
    assert client.get("/api/audio", headers=H).json()["files"] == ["song.mp3"]

    r = client.post("/api/audio/source", headers=H, json={"source": "synthetic"})
    assert r.status_code == 200 and r.json()["source"] == "synthetic"
    assert client.get("/api/audio", headers=H).json()["spec"] == {"source": "synthetic"}
    assert client.post("/api/audio/source", headers=H, json={"source": "file", "file": "nope.mp3"}).status_code == 422
    assert client.post("/api/audio/source", headers=H, json={"source": "bogus"}).status_code == 422

    r = client.post("/api/audio/source", headers=H, json={"source": "file", "file": "song.mp3", "play": False})
    assert r.status_code == 200 and r.json()["source"] == "file"
    assert client.delete("/api/audio/files/song.mp3", headers=H).status_code == 409   # in use
    client.post("/api/audio/source", headers=H, json={"source": "none"})
    assert client.delete("/api/audio/files/song.mp3", headers=H).status_code == 200
