import os
import time

import pytest
from fastapi.testclient import TestClient

from backend.config import MAX_BYTES, Settings
from backend.main import create_app
from backend.media import ffmpeg


@pytest.fixture(scope="session")
def video(tmp_path_factory):
    path = tmp_path_factory.mktemp("media") / "test.mp4"
    ffmpeg(
        "-f", "lavfi", "-i", "testsrc2=size=240x136:rate=12:duration=4", "-c:v", "libx264", path
    )
    return path.read_bytes()


@pytest.fixture
def app(tmp_path):
    return create_app(Settings(data=tmp_path, engine="cpu", password="", secure=False, host=""))


@pytest.fixture
def client(app):
    with TestClient(app, headers={"X-Andaaz": "1"}) as c:
        c.get("/api/config")
        yield c


def submit(c, video, notes="00:00 Add 2 cups of milk.\n00:02 Stir until it boils."):
    response = c.post(
        "/api/recipes",
        files={"video": ("../../x.mp4", video, "video/mp4")},
        data={"notes": notes, "title": "Chai"},
    )
    assert response.status_code == 202, response.text
    url = "/api/recipes/" + response.json()["id"]
    for _ in range(120):
        row = c.get(url).json()
        if row["state"] in {"ready", "failed"}:
            return url, row
        time.sleep(0.1)
    pytest.fail("Worker did not finish")


def test_session_cookie(client):
    res = client.get("/api/config")
    assert "httponly" in res.headers["set-cookie"].lower()
    assert "samesite=strict" in res.headers["set-cookie"].lower()
    assert res.headers["cache-control"] == "private, no-store"


def test_private_kitchen_password(tmp_path):
    with TestClient(create_app(Settings(data=tmp_path, password="hello", engine="cpu"))) as c:
        assert c.get("/api/config").status_code == 401
        assert c.get("/api/config", auth=("cook", "hello")).status_code == 200


def test_disallow_cross_site(client):
    assert (
        client.post("/api/recipes", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    )


def test_reject_large_request(client):
    assert (
        client.post(
            "/api/recipes", headers={"Content-Length": str(MAX_BYTES + 2 * 1024**2)}, content=b"x"
        ).status_code
        == 413
    )


def test_mislabeled_file(client):
    assert client.post("/api/recipes", files={"video": ("test.mp4", b"text")}).status_code == 415


def test_broken_container(client, tmp_path):
    url, row = submit(client, b"0000ftypbroken")
    assert row["state"] == "failed"
    assert client.get(url + "/media/clip.mp4").status_code == 404
    assert not list((tmp_path / "clips").iterdir())


def test_silent_video(client, video):
    _, row = submit(client, video, notes="")
    assert row["state"] == "failed" and "no audio" in row["error"]


def test_upload_edit_range_access_delete(client, video, tmp_path):
    url, row = submit(client, video)
    assert row["state"] == "ready", row
    assert row["frames"] == 4
    assert row["steps"][1]["cue"] == "until it boils"
    assert row["ingredients"][0]["amount"] == "2 cups"
    assert client.get(url + "/media/upload").status_code == 404
    assert client.get(url + "/media/frame_000.jpg").content.startswith(b"\xff\xd8")
    partial = client.get(url + "/media/clip.mp4", headers={"Range": "bytes=0-99"})
    assert partial.status_code == 206 and len(partial.content) == 100
    edit = {k: row[k] for k in ["revision", "title", "cook", "ingredients", "steps"]}
    edit["title"] = "My chai"
    edit["steps"][0]["moment"] = 10
    assert client.put(url, json=edit).status_code == 422
    edit["steps"][0]["moment"] = 1
    edit["steps"][0]["source"] = 1000
    assert client.put(url, json=edit).status_code == 422
    edit["steps"][0]["source"] = 0
    saved = client.put(url, json=edit)
    assert saved.status_code == 200 and saved.json()["revision"] == 2
    assert saved.json()["sources"] == row["sources"]
    assert client.put(url, json=edit).status_code == 409
    assert client.get("/api/recipes").json()[0]["title"] == "My chai"
    token = client.cookies.get("kitchen")
    client.cookies.clear()
    assert not client.get("/api/recipes").json()
    for path in [url, url + "/media/clip.mp4"]:
        assert client.get(path).status_code == 404
    assert client.put(url, json=edit).status_code == 404
    assert client.delete(url).status_code == 404
    client.cookies.clear()
    client.cookies.set("kitchen", token)
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert not list((tmp_path / "clips").iterdir())


@pytest.mark.skipif(
    not os.getenv("SPEECH_FIXTURE"),
    reason="Set SPEECH_FIXTURE and WHISPER_MODEL to test real ASR",
)
def test_real_whisper(client):
    from pathlib import Path

    _, row = submit(client, Path(os.environ["SPEECH_FIXTURE"]).read_bytes(), notes="")
    assert row["state"] == "ready", row
    assert row["method"] == "cpu" and row["transcript"] and row["steps"]


def test_duration_cap(tmp_path, monkeypatch):
    from backend import media
    from backend.models import ClipError

    monkeypatch.setattr(media, "MAX_SECONDS", 1)
    path = tmp_path / "test.mp4"
    ffmpeg("-f", "lavfi", "-i", "testsrc2=size=120x88:rate=8:duration=3", "-c:v", "libx264", path)
    path.rename(tmp_path / "upload")
    with pytest.raises(ClipError, match="longer"):
        media.normalize(tmp_path)


def test_vague_gesture_burst_frames_and_media_route(client, video):
    url, row = submit(
        client,
        video,
        notes="00:00 Add thoda sa ghee.\n00:02 Stir until golden brown.",
    )
    assert row["state"] == "ready", row
    src = row["sources"][0]
    assert src["gestureWindow"] is not None
    assert len(src["gestureFrames"]) >= 2
    first_burst = src["gestureFrames"][0]["file"]
    assert client.get(url + "/media/" + first_burst).content.startswith(b"\xff\xd8")
    assert client.get(url + "/media/gesture_00_00.txt").status_code == 404


def test_visual_state_change_detection_cpu(client):
    # First 2s warm dark orange (carrots), next 2s bright milky cream (milk added).
    fd = client
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "transition.mp4"
        ffmpeg(
            "-f",
            "lavfi",
            "-i",
            "color=c=#8c3c14:s=240x136:d=2:r=12",
            "-f",
            "lavfi",
            "-i",
            "color=c=#ebe6dc:s=240x136:d=2:r=12",
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0",
            "-c:v",
            "libx264",
            clip,
        )
        _, row = submit(
            fd,
            clip.read_bytes(),
            notes="00:00 Roast the carrots.\n00:01 Add thoda sa milk.",
        )
    assert row["state"] == "ready", row
    src = row["sources"][1]
    assert "brightened" in src.get("visualNote", "").lower()
    assert src["beforeMoment"] < src["afterMoment"]


def test_sse_events_multilang_and_store_requeue(client, video, tmp_path):
    from backend.store import Store

    res = client.post(
        "/api/recipes",
        files={"video": ("clip.mp4", video, "video/mp4")},
        data={
            "notes": "00:00 Add 1 tsp jeera.",
            "title": "Tamil Tadka",
            "language": "ta",
            "retention_days": "1",
        },
    )
    assert res.status_code == 202
    key = res.json()["id"]
    with client.stream("GET", f"/api/recipes/{key}/events") as stream:
        assert stream.status_code == 200
        body = "".join(stream.iter_text())
    assert '"state": "ready"' in body

    token = client.cookies.get("kitchen")
    client.cookies.clear()
    assert client.get(f"/api/recipes/{key}/events").status_code == 404
    client.cookies.set("kitchen", token)

    db = Store(tmp_path / "retry_db")
    db.start()
    db.enqueue("r1", "u1", "Test", "", {}, retention=1)
    claimed = db.claim()
    assert claimed["attempts"] == 1
    db.requeue("r1", 0, "Retrying")
    reclaimed = db.claim()
    assert reclaimed["attempts"] == 2


def test_delete_removes_hash_cache(tmp_path):
    from backend.store import Store

    db = Store(tmp_path)
    db.start()
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    cache_file = "0123456789abcdef01234567_hi.json"
    (cache_dir / cache_file).write_text("{}", encoding="utf8")
    db.enqueue("c1", "u1", "T1", "", {})
    db.claim()
    db.finish(
        "c1",
        result={
            "title": "T1",
            "duration": 2.0,
            "ingredients": [],
            "steps": [],
            "sources": [],
            "cacheFile": cache_file,
        },
    )
    (tmp_path / "clips" / "c1").mkdir(parents=True)
    db.remove("u1", "c1")
    assert not (cache_dir / cache_file).exists()
    assert not (tmp_path / "clips" / "c1").exists()
