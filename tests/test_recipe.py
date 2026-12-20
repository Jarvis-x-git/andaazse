import json
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock

import pytest

from backend.aws import group_words, merge_transcripts, select_analysis_frames, speech
from backend.config import ROOT, Settings
from backend.engines import adapt_gpu
from backend.models import ClipError
from backend.recipe import draft, ingredients, parse_notes
from backend.store import Store
from ml.src.align import align


def test_original_classifier():
    data = json.loads((ROOT / "ml/data/sample_input.json").read_text())
    model = json.loads((ROOT / "ml/models/model.json").read_text())
    expected = json.loads((ROOT / "ml/results/sample_matches.json").read_text())
    actual = align(data["segments"], data["frames"], model)
    assert actual[0]["frame"]["frame_key"] == "b.jpg"
    assert actual[1]["status"] == "unmatched"
    assert actual[0]["score"] == pytest.approx(expected[0]["score"])


def test_candidate_is_linked_to_source_not_a_fake_confidence():
    data = json.loads((ROOT / "ml/data/sample_input.json").read_text())
    r = draft(
        "X",
        data["segments"],
        40,
        data["frames"],
        actions=[{"ids": [0], "instruction": "Add ghee."}],
    )
    assert r["steps"][0]["moment"] == 6 and r["sources"][0]["matched"]
    assert r["sources"][0]["flags"]
    assert r["ingredients"][0]["amount"] == ""


@pytest.mark.parametrize(
    "bad",
    ["", "00:08 Add milk", "00:05 A\n00:04 B", "xx:xx Go", "00:60 bad", "00:00 Test\n00:00 Test"],
)
def test_bad_timestamps(bad):
    with pytest.raises(ClipError):
        parse_notes(bad, 8)


@pytest.mark.parametrize(
    "text,value",
    [
        ("Add 1/2 cup of milk.", "1/2 cup"),
        ("Add 1 1/2 cups milk.", "1 1/2 cups"),
        ("Add milk, then add 2 cups of milk.", ""),
        ("Add 2 cups milk. Stir the milk.", "2 cups"),
        ("Add less than 1 cup milk.", ""),
        ("A little milk.", ""),
        ("Add 2 cups milk, add more milk.", ""),
    ],
)
def test_amounts(text, value):
    assert ingredients([{"text": text}]) == [{"name": "milk", "amount": value}]


def test_no_hallucinated_number():
    r = draft(
        "X",
        parse_notes("00:00 Add ghee", 2),
        2,
        actions=[{"ids": [0], "instruction": "Add 18 tbsp ghee."}],
    )
    assert r["steps"][0]["instruction"] == "Add ghee"
    assert "Number missing" in r["sources"][0]["flags"][0]


def test_gpu_conflict_kept_separate(tmp_path):
    source = ROOT / "ml/results"
    recipe = json.loads((source / "recipe.json").read_text())
    seg = [{"text": "Test", "start_s": i * 4, "end_s": (i + 1) * 4} for i in range(7)]
    seg[3]["text"] = "Add 2 tsp wheat flour."
    (tmp_path / "evidence.json").write_text(json.dumps({"segments": seg, "frames": []}))
    (tmp_path / "checks.json").write_bytes((source / "checks.json").read_bytes())
    result = adapt_gpu(tmp_path, recipe, 36, "")
    assert result["ingredients"][1]["amount"] == ""
    assert result["checks"][1]["screen"] == "2 tbsp"
    assert any("Confirm the unit" in warning for s in result["sources"] for warning in s["flags"])


def test_aws_word_timing():
    def word(t, w):
        return {
            "start_time": str(t),
            "end_time": str(t + 0.25),
            "alternatives": [{"content": w}],
            "type": "pronunciation",
        }

    rows = [
        word(0, "Add"),
        word(0.4, "milk"),
        {"type": "punctuation", "alternatives": [{"content": "."}]},
        word(1, "Stir"),
    ]
    assert group_words(rows) == [
        {"text": "Add milk.", "start_s": 0.0, "end_s": 0.65},
        {"text": "Stir", "start_s": 1.0, "end_s": 1.25},
    ]


@pytest.mark.parametrize("state", ["COMPLETED", "FAILED"])
def test_cloud_cleanup(state):
    s3, client = Mock(), Mock()
    client.get_transcription_job.return_value = {
        "TranscriptionJob": {"TranscriptionJobStatus": state}
    }
    s3.get_object.return_value = {"Body": BytesIO(b'{"results":{"items":[]}}')}

    def run():
        return speech(s3, client, "bucket", Path("x.wav"), "hi")

    if state == "FAILED":
        with pytest.raises(ClipError):
            run()
    else:
        assert run() == []
    assert client.start_transcription_job.call_args.kwargs["LanguageCode"] == "hi-IN"
    assert s3.delete_object.call_count == 2
    client.delete_transcription_job.assert_called_once()


def test_cloud_requires_access_password():
    with pytest.raises(ValueError):
        Settings(engine="aws", bucket="b", model="m", password="")


def test_restart_and_expiry(tmp_path):
    db = Store(tmp_path)
    db.start()
    db.enqueue("a", "user", "First", "", {})
    db.enqueue("b", "user", "Second", "", {})
    assert db.claim()["id"] == "a"
    db.start()
    assert db.get("user", "a")["state"] == "failed"
    assert db.claim()["id"] == "b"
    with db.connect() as connection:
        connection.execute("update recipes set updated=0")
    db.expire(1)
    assert [r["id"] for r in db.list("user")] == ["b"]


def test_no_silent_unit_swap():
    r = draft(
        "X",
        parse_notes("00:00 Add 2 tsp flour", 2),
        2,
        actions=[{"ids": [0], "instruction": "Add 2 tbsp flour."}],
    )
    assert r["steps"][0]["instruction"] == "Add 2 tsp flour"
    assert "unit missing" in r["sources"][0]["flags"][0]


def test_all_manual_notes_preserved():
    r = draft(
        "X", parse_notes("00:00 Add carrots\n00:01 It should look shiny", 3), 3, method="notes"
    )
    assert len(r["steps"]) == 2


def test_old_job_cleanup_leaves_unrelated_files(tmp_path):
    unrelated = tmp_path / "clips" / "personal"
    unrelated.mkdir(parents=True)
    Store(tmp_path).start()
    assert unrelated.exists()


def test_hinglish_ingredients_vague_and_cues():
    segs = parse_notes(
        "00:00 Garam kadhai mein thoda sa ghee daalo.\n"
        "00:02 1/2 cup besan aur 1 pinch hing milao jab tak khushboo na aaye.",
        6,
    )
    items = {x["name"]: x["amount"] for x in ingredients(segs)}
    assert "ghee" in items and items["ghee"] == ""
    assert items["gram flour"] == "1/2 cup"
    assert items["asafoetida"] == "1 pinch"
    r = draft("Besan", segs, 6)
    assert any("Check the gesture" in f for f in r["sources"][0]["flags"])
    assert "jab tak" in r["steps"][1]["cue"].lower()


def test_bilingual_alignment_fallback():
    segs = [{"start_s": 2.0, "end_s": 5.0, "text": "Kadhai mein pyaaz aur tamatar bhuno"}]
    frames = [
        {"timestamp_s": 1, "frame_key": "frame_001.jpg", "description": "Empty steel bowl"},
        {
            "timestamp_s": 4,
            "frame_key": "frame_004.jpg",
            "description": "Roasting chopped onions and tomatoes in pan",
        },
    ]
    r = draft("Sabzi", segs, 10, frames)
    assert r["sources"][0]["matched"] is True
    assert r["sources"][0]["matchKind"] == "bilingual"
    assert r["steps"][0]["moment"] == 4


def test_aws_frame_selection_prioritizes_vague_windows(tmp_path):
    from backend.media import ffmpeg

    clip = tmp_path / "clip.mp4"
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=240x136:rate=12:duration=5",
        "-c:v",
        "libx264",
        clip,
    )
    files = []
    for i in range(5):
        p = tmp_path / f"frame_{i:03d}.jpg"
        p.write_bytes(b"jpg")
        files.append(p)
    segs = [
        {"start_s": 0.0, "end_s": 1.2, "text": "Add thoda sa ghee"},
        {"start_s": 3.0, "end_s": 4.5, "text": "Stir the carrots"},
    ]
    picked = select_analysis_frames(tmp_path, files, segs, 5.0, max_images=8)
    labels = [row[3] for row in picked]
    assert any("gesture window for speech #0" in lbl for lbl in labels)


def test_aws_end_to_end_pipeline(tmp_path, monkeypatch):
    import sys
    import types

    from backend.aws import Action, Interpretation, Observation, aws
    from backend.media import ffmpeg

    clip = tmp_path / "clip.mp4"
    ffmpeg(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=240x136:rate=12:duration=5",
        "-f",
        "lavfi",
        "-i",
        "anullsrc=r=16000:cl=mono",
        "-t",
        "5",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        clip,
    )
    for i in range(5):
        (tmp_path / f"frame_{i:03d}.jpg").write_bytes(b"\xff\xd8\xff\xd9")

    items = [
        {
            "start_time": "0.2",
            "end_time": "0.6",
            "alternatives": [{"content": "Add"}],
            "type": "pronunciation",
        },
        {
            "start_time": "0.7",
            "end_time": "1.1",
            "alternatives": [{"content": "thoda"}],
            "type": "pronunciation",
        },
        {
            "start_time": "1.2",
            "end_time": "1.5",
            "alternatives": [{"content": "sa"}],
            "type": "pronunciation",
        },
        {
            "start_time": "1.6",
            "end_time": "2.0",
            "alternatives": [{"content": "ghee."}],
            "type": "pronunciation",
        },
    ]
    s3 = Mock()
    s3.get_object.return_value = {
        "Body": BytesIO(json.dumps({"results": {"items": items}}).encode())
    }
    transcribe = Mock()
    transcribe.get_transcription_job.return_value = {
        "TranscriptionJob": {"TranscriptionJobStatus": "COMPLETED"}
    }
    session = Mock()
    session.client.side_effect = lambda name, **_: s3 if name == "s3" else transcribe

    boto3_mod = types.ModuleType("boto3")
    boto3_mod.Session = lambda **_: session
    botocore_mod = types.ModuleType("botocore")
    botocore_cfg = types.ModuleType("botocore.config")
    botocore_cfg.Config = lambda **_: object()
    strands_mod = types.ModuleType("strands")
    strands_models = types.ModuleType("strands.models")

    captured = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            pass

        def __call__(self, content, structured_output_model=None):
            captured["labels"] = [c["text"] for c in content if "text" in c]
            out = Interpretation(
                title="Gajar Halwa",
                ingredients=["ghee"],
                actions=[
                    Action(
                        ids=[0],
                        translation="Add a little ghee.",
                        instruction="Warm a little ghee in the pan.",
                        cue="Ghee melts and shimmers before carrots go in.",
                        gesture_estimate="Visual estimate: ~1 tbsp ghee from spoon — confirm",
                        moment_s=1.5,
                        before_s=0.0,
                        after_s=3.0,
                    )
                ],
                frames=[
                    Observation(
                        second=1.5,
                        description="Pouring melted ghee from a spoon into pan",
                        state_change="Pan surface turns glossy",
                    )
                ],
            )
            return types.SimpleNamespace(structured_output=out)

    strands_mod.Agent = FakeAgent
    strands_models.BedrockModel = lambda **kwargs: object()

    monkeypatch.setitem(sys.modules, "boto3", boto3_mod)
    monkeypatch.setitem(sys.modules, "botocore", botocore_mod)
    monkeypatch.setitem(sys.modules, "botocore.config", botocore_cfg)
    monkeypatch.setitem(sys.modules, "strands", strands_mod)
    monkeypatch.setitem(sys.modules, "strands.models", strands_models)

    settings = Settings(
        data=tmp_path,
        engine="aws",
        bucket="test-bucket",
        model="anthropic.claude",
        password="secret",
    )
    phases = []
    result = aws(tmp_path, {"title": "", "language": "hi"}, 5.0, settings, phases.append)
    assert result["title"] == "Gajar Halwa"
    assert result["method"] == "aws"
    assert any("gesture window" in lbl for lbl in captured["labels"])
    src = result["sources"][0]
    assert src["gestureEstimate"].startswith("Visual estimate:")
    assert src["beforeMoment"] == 0.0 and src["afterMoment"] == 3.0
    assert len(src["gestureFrames"]) >= 2


def test_safety_flags_and_ingredient_normalization():
    segs = parse_notes(
        "00:00 Heat hot oil and add 1 tsp jeera.\n"
        "00:02 Add chicken and 1/2 cup milk with almonds.",
        6,
    )
    r = draft(
        "Curry",
        segs,
        6,
        items=[
            {"name": "jeera", "amount": "1 tsp"},
            {"name": "milk", "amount": "1/2 cup"},
            {"name": "almonds", "amount": ""},
            {"name": "chicken", "amount": ""},
        ],
    )
    names = [x["name"] for x in r["ingredients"]]
    assert "cumin seeds" in names
    joined = " ".join(r["safetyFlags"]).lower()
    assert "dairy" in joined and "tree nuts" in joined
    assert "splatter" in joined and "poultry" in joined


def test_low_confidence_cue_suppressed():
    r = draft(
        "X",
        parse_notes("00:00 Stir carrots", 4),
        4,
        actions=[
            {
                "ids": [0],
                "instruction": "Stir carrots",
                "cue": "Carrots look dark",
                "cue_confidence": 0.2,
            }
        ],
    )
    assert r["steps"][0]["cue"] == ""


def test_dual_language_transcript_merge():
    hi = [{"start_s": 0.0, "end_s": 2.0, "text": "Thoda sa ghee", "confidence": 0.6}]
    en = [{"start_s": 0.1, "end_s": 1.9, "text": "Add a little ghee", "confidence": 0.9}]
    merged = merge_transcripts(hi, en)
    assert merged[0]["text"] == "Add a little ghee"


def test_llm_schema_fuzzing():
    segs = [{"start_s": 0.0, "end_s": 2.0, "text": "Add ghee"}]
    bad_actions = [
        {"ids": [-1, 99], "instruction": "Invalid ids"},
        {"ids": [0], "instruction": "   "},
        {"ids": [0], "instruction": "Add 999 kg ghee", "moment": 999.0, "before_s": -5.0},
    ]
    r = draft("A" * 200, segs, 2.0, actions=bad_actions)
    assert len(r["title"]) == 120
    assert r["steps"][0]["instruction"] == "Add ghee"
    assert 0 <= r["steps"][0]["moment"] <= 2.0
    assert "beforeMoment" not in r["sources"][0]


def test_benchmark_suite_passes():
    from scripts.benchmark import run_benchmark

    report = run_benchmark()
    assert report["confirm_flag_recall"] == 1.0
    assert report["hallucination_guard_rate"] == 1.0
    assert report["ingredient_accuracy"] == 1.0


def test_presign_policy_and_s3_header_validation(monkeypatch):
    import sys
    import types

    from backend.aws import presign_s3_upload, verify_s3_upload_header

    captured = {}

    class FakeS3:
        def generate_presigned_post(self, **kwargs):
            captured.update(kwargs)
            return {"url": "https://s3.example.com", "fields": {"key": kwargs["Key"]}}

    boto3_mod = types.ModuleType("boto3")
    boto3_mod.Session = lambda **_: types.SimpleNamespace(client=lambda name: FakeS3())
    monkeypatch.setitem(sys.modules, "boto3", boto3_mod)

    owner = "abcdef0123456789fedcba9876543210"
    res = presign_s3_upload("us-east-1", "my-bucket", owner, max_bytes=12345)
    assert res["key"].startswith(f"andaaz/uploads/{owner[:16]}/")
    assert res["expiresIn"] == 180
    assert ["content-length-range", 1, 12345] in captured["Conditions"]
    assert ["starts-with", "$Content-Type", "video/"] in captured["Conditions"]

    fake_client = Mock()
    with pytest.raises(ClipError, match="Invalid upload key"):
        verify_s3_upload_header(fake_client, "my-bucket", owner, "andaaz/uploads/other/bad")

    fake_client.head_object.return_value = {"ContentLength": 100}
    fake_client.get_object.return_value = {"Body": BytesIO(b"not-a-video-header")}
    with pytest.raises(ClipError, match="MP4, MOV or WebM"):
        verify_s3_upload_header(fake_client, "my-bucket", owner, res["key"])

    fake_client.get_object.return_value = {"Body": BytesIO(b"\x00\x00\x00\x20ftypisom1234")}
    assert verify_s3_upload_header(fake_client, "my-bucket", owner, res["key"]) == "mov"
