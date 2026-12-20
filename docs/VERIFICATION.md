# Verification report

## Results

The same 35-test Python suite ran in 20 fresh processes with temporary databases and the real CPU speech test enabled. All 700 test executions passed. These are 35 distinct tests repeated 20 times. The per-run output is in test-runs.txt.

The suite checks the supplied classifier, frame selection, bad timestamps, fractions, repeated ingredients, unsupported numbers and units, contradictory OCR, cloud cleanup with test doubles, retention and restart behavior, cross-browser isolation, request limits, invalid containers, silent clips, duration limits, video byte ranges, editing, stale writes and deletion.

Separate checks completed on Linux with Python 3.12, Node 24 and Chromium.

- Built the Next.js static export, ran TypeScript checks, and repeated the production build from a clean npm install.
- Tested the Next development proxy against FastAPI using a real multipart upload.
- Installed Python packages into clean environments, ran the dependency check and tested the launcher’s model preparation. Downloaded Whisper base and repeated transcription offline using the cache.
- Inspected the home layout at 320, 390, 768, 1024 and 1440 pixels. Checked the editor on desktop and mobile.
- Automated sample navigation, JSON download, camera and microphone simulation, WebM recording, MP4 upload and real English speech recognition, half-speed playback, frame comparison, edits, save, reload, cook mode, search and removal.
- Compared every original ML file with the input archive. All 24 match. ORIGINAL_ML.sha256 records their checksums.
- Resolved Windows x64 Python 3.13 wheels for the CPU stack. Windows execution still needs a device test.

## Bugs fixed during verification

| Symptom | Resolution |
| --- | --- |
| Whisper raised a decoder argument error | Pinned PyAV to a compatible version and repeated actual transcription. |
| Several actions became one step | Split at a comma before a cooking verb while retaining word timestamps. |
| A repeated mention erased an explicit amount | Distinguish stirring an ingredient from adding more. |
| A generated teaspoon-to-tablespoon swap could retain the same number | Check unit-bearing quantities against the quote and flag discrepancies. |
| Bodyless DELETE returned 411 | Allow omitted content length for deletion. |
| Narrow header wrapped into the page | Adjusted compact navigation and added a layout assertion. |
| Cook’s byline broke across lines | Kept the label together and let its input shrink. |
| First-run download failed behind a proxy | Included SOCKS support and enabled the ordinary HTTP model download path. |
| Accidental cleanup of unrelated subdirectories was possible | Restricted startup cleanup to generated job directory names. |

## Reproduce

Activate a Python virtual environment with requirements-dev.txt installed. Build the frontend if needed. Run the following from the root in a POSIX shell.

```sh
python -m scripts.prepare
export SPEECH_FIXTURE=tests/fixtures/speech.mp4
python -m pytest -q
python scripts/repeat_checks.py
ruff check backend tests scripts launch.py
ruff format --check backend tests scripts launch.py
npm --prefix frontend run check
python -m playwright install chromium
BROWSER_ASR=1 sh scripts/qa.sh
```

Without SPEECH_FIXTURE, pytest skips the real ASR test. Without BROWSER_ASR the browser test uses a timestamped transcript. CHROMIUM_PATH can point to an existing compatible Chromium executable.

## Remaining validation

No AWS billable inference, physical CUDA run, Docker build or native Windows launch was performed here. The GPU adapter used archived recipe and OCR data with a reconstructed transcript in tests. AWS service calls used test doubles. Browser camera tests used a virtual device. The speech fixture is synthetic English, so accuracy on real Hindi or Hinglish cooking clips remains unmeasured. The project has not undergone a public load test or independent security review.
