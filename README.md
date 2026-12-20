# Andaaz Se

Turn a short cooking video into an editable recipe. When the cook says “thoda sa”, check the original gesture, pin the useful moment and write what a first-time cook should see.

## Start on Windows

1. Extract the whole ZIP to a writable folder. Keep the folders together.
2. Install 64-bit Python 3.12 or use your existing Python 3.11 or 3.13 installation.
3. Double-click **Start-Windows.bat**. On the first run it creates a local virtual environment, installs the Python packages and opens [the app](http://127.0.0.1:8000). Keep the terminal open. Press Ctrl+C to finish.

The ZIP includes a built Next.js frontend. You only need Node.js to change or rebuild it. Run from the extracted folder, not from the archive viewer. If using PowerShell, the equivalent command is `py -3.13 launch.py` for Python 3.13. On macOS or Linux run `python3 launch.py`. Port 8000 must be free.

### Prepare for the demo

Run `python launch.py --prepare` once online using the same user account as the demo. This installs dependencies, downloads the default multilingual Whisper base model (about 148 MB) and transcribes the included English test clip. The test pattern and synthetic voice exercise the pipeline. They do not demonstrate visual cooking accuracy. Set `HF_HUB_OFFLINE=1` in .env after the download for offline use.

- Choose **Sample recipe** to explore the handwritten halwa example. It uses an illustrative photo and authored steps.
- Choose **Upload video** or **Record** for an actual draft. Keep the video under two minutes and 100 MiB. MP4, MOV and WebM are accepted. The server normalizes the video to H.264/AAC MP4. A browser that cannot play the original format may still play the processed clip.
- Pick Hindi, English or automatic detection. Give the dish a name. CPU mode translates speech into English and groups it into draft instructions. Recipe names default to “Family recipe” on CPU.
- Use **½× speed** and **Compare before & after**. Click a thumbnail or scrub the video and click **Pin**. A suggested moment can be wrong, especially with a moving camera.
- Check measurements, revise the instructions and add missing cues. Mark reviewed steps, then save. **Cook mode** shows one step at a time. Read-aloud uses the voices available in the browser.
- If speech is unclear, upload again and select **Use my own timestamped transcript**. Add one line per step. This mode skips model downloads and external inference.

```text
00:00 Warm a little ghee in the pan.
00:05 Add the grated carrots and stir until the strands soften.
00:14 Pour in the milk.
```

**Privacy and storage.** Ask permission before filming. The cookbook belongs to a random HTTP-only cookie in this browser. Keep the same browser profile and host. Clearing cookies or switching between localhost and 127.0.0.1 creates a different cookbook. The local default keeps drafts, frames and processed recordings under var/ for 30 days from the last save. The cleanup task runs hourly while the server is running. Delete a recipe sooner from My cookbook. Export JSON for recipe data and transcript, or print to PDF for a permanent cooking copy. Neither export embeds the entire recording.

## What runs where

| Mode | Speech and frames | What to check |
| --- | --- | --- |
| CPU, default | Faster Whisper, phrase splitting, common ingredient names, explicit amounts and cue words. Samples local motion near vague language. | Motion can be a camera move. The CPU path does not identify objects, infer spoon sizes or translate a gesture into grams. |
| Manual transcript | User-provided timestamps, original frames and local motion analysis. | Text remains in the supplied language. Each line becomes a step. |
| GPU, optional | The original ml/inference.py CLI invokes Whisper, Qwen vision and text, grounding, and optional yellow-label OCR. | Requires a dedicated CUDA environment. Weak captions and unit conflicts need review. |
| AWS, optional | S3, Amazon Transcribe, a Strands agent using a multimodal Bedrock model, then the original frame matcher. | Cloud charges apply. Only enable after configuring access controls, retention and consent. |

All modes save the draft separately from the supporting evidence. GPU and AWS adapters call the supplied ml/src/align.py matcher on frame captions with its existing weights. A candidate is a suggestion. An unmatched frame stays marked for review. The archived benchmark in ml/results/RESULTS.md measures caption ranking on its particular test set. It provides no end-to-end accuracy estimate for this app.

## Development

Use Python 3.12 and Node 24 for parity with the build. The application runs as a single FastAPI process with a background worker and durable SQLite queue. Client routes use URL fragments, so the built interface works without a separate Node server.

```sh
python -m venv .venv
# On Windows use .venv\Scripts\activate.bat in Command Prompt
# On POSIX shells use source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cd frontend
npm ci
npm run build
npm run check
cd ..
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

For hot reload leave FastAPI running and run `npm run dev` inside frontend in another terminal. Use [the Next.js dev server](http://127.0.0.1:3000). It forwards /api to port 8000. Run `npm run build` again to refresh frontend/out. A fresh Git clone requires this build because generated outputs are ignored. The distribution ZIP already has it.

### Docker

Run `docker compose up --build` from the project root to build the CPU app. Open [the local app](http://127.0.0.1:8000). The named recipes and speech volumes retain data and downloaded models when the container restarts. Use `docker compose down` to stop it. The supplied Compose file is for a local CPU deployment.

### Project map

| Location | Purpose |
| --- | --- |
| frontend/app, components, lib | Next.js App Router, React with TypeScript, camera, recipe reviewer and cookbook |
| backend/main.py, store.py, worker.py | HTTP routes, browser-scoped storage, queue, retention and error handling |
| backend/media.py, engines.py, recipe.py, aws.py | Video normalization, CPU and GPU adapters, evidence checks and cloud integration |
| ml/ | All 24 original files, unchanged, including the archived notebooks and outputs |
| tests/, scripts/, .github/workflows/ | Automated tests, browser flow, model preparation and CI |
| docs/ | Deployment, API, verification and demo notes |

See [the demo plan](docs/DEMO.md), [deployment and API notes](docs/OPERATIONS.md) and [test report](docs/VERIFICATION.md). The original Git database, personal recordings, virtual environments, node_modules and cloud credentials are excluded. To work in the original Git clone, copy the added files into the checkout and keep its existing .git and ml directories.

### Credits

The original model and notebooks are supplied by the project team. See ml/data/DATA.md for provenance. The opening kitchen photograph was generated for this interface. The halwa walkthrough is illustrative. Local DM Sans, Fraunces and Caveat fonts have their OFL notices under frontend/public/assets. Icons use lucide-react. Check the original sample imagery, datasets and model licenses before making the repository public. The server never publishes the archived results directory.
