"""Cache Whisper and prove it can decode a short test clip before a live demo."""

from backend.config import ROOT, Settings
from backend.engines import transcribe

if __name__ == "__main__":
    model = Settings().whisper
    print(f"Preparing {model} on CPU. The first run may take a few minutes.", flush=True)
    lines = transcribe(ROOT / "tests/fixtures/speech.mp4", model, "en")
    if not lines:
        raise SystemExit("No speech detected on the test recording.")
    for line in lines:
        print(f"{line['start_s']:>5.1f}s  {line['text']}")
