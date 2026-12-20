# Running the service

Copy .env.example to .env in the project root. The application reads settings at startup. Existing environment variables win. Choose one engine per deployment.

## Local GPU

1. In a separate Python environment install a compatible CUDA PyTorch and torchvision build, then the packages in ml/requirements.txt. Put ffmpeg and ffprobe on PATH. Install Tesseract with English data if using OCR.
2. Check ml/README.md and run the supplied CLI directly on a short clip first. The first run downloads several large models.
3. Set ENGINE=gpu and GPU_PYTHON to the absolute Python executable in that environment. Set GPU_OCR=1 for the supplied yellow-label check. Run the normal launcher from the web app environment.

The adapter runs the original CLI in a separate process with a unique output directory and a 30-minute parent timeout. Review evidence before use. If the OCR disagrees with the transcript, the amount is left blank and the instruction asks for confirmation. The GPU worker deletes the intermediate run directory once the draft is stored. The bundled CPU image lacks CUDA and the separate GPU environment.

## AWS setup

Use a private regional S3 bucket with public access blocked, encryption at rest and an expiry rule covering the andaaz/ prefix. Include noncurrent versions if versioning is enabled. Configure an IAM role or local AWS profile through the SDK credential chain. Keep credentials outside source control. Grant only the intended prefix and model access.

- The runtime needs S3 upload, read and delete access and any multipart permissions the SDK needs. Ensure Amazon Transcribe can read the input and write the transcript in this bucket.
- Allow transcribe:StartTranscriptionJob, transcribe:GetTranscriptionJob and transcribe:DeleteTranscriptionJob. The bucket and service region must agree.
- Use a Bedrock model or inference profile available to the account with image input, tool use for structured outputs and support for the supplied inference settings. Allow the required InvokeModel and streaming operations on that model. Check any cross-region processing policy first.
- Set ENGINE=aws, AWS_REGION, TRANSCRIBE_BUCKET, BEDROCK_MODEL_ID and a long unique ACCESS_PASSWORD. Run `python launch.py --aws`. The Basic auth username is cook. Use TLS for any non-loopback access.
- Run one authorized clip and inspect the transcript, timestamps, evidence flags, service logs and deletion of both objects. There is no silent fallback to local processing after a cloud failure.

The app uploads mono WAV audio to S3. It retrieves the completed JSON from the same bucket and attempts to remove the job and both objects in a finally block. An interrupted job may finish later. The lifecycle rule covers orphaned outputs. The vision agent receives a transcript and sampled images. Review provider data handling before enabling this for family recordings. Manual notes bypass the cloud path.

## API contract

Use the same browser session for every request. Start with GET /api/config to receive the kitchen cookie. Mutations require the X-Andaaz header with value 1. Upload and edit bodies need a fixed Content-Length. Browsers set it when given FormData or a JSON string.

| Method and route | Result |
| --- | --- |
| GET /healthz | Liveness response |
| GET /api/config | Active engine, retention days and upload size |
| POST /api/recipes | Multipart video, optional title, cook, language (auto, hi, en), notes. Returns 202 and id. |
| GET /api/recipes | Summaries for the current browser |
| GET /api/recipes/{id} | Poll until ready or failed. Intermediate states are queued and running. |
| GET /api/recipes/{id}/media/clip.mp4 | Browser-scoped video with HTTP range support |
| GET /api/recipes/{id}/media/frame_000.jpg | Zero-based frames, one per second |
| PUT /api/recipes/{id} | Send revision, title, cook, ingredients and steps. Stale revisions return 409. |
| DELETE /api/recipes/{id} | Delete the recipe and clip. Wait for a running job to finish. |

An ingredient has name and amount. A step has instruction, cue, moment in seconds, checked and a zero-based source index or null for a manual step. The backend preserves the original sources and transcript across edits. A reference to another browser’s clip returns 404.

## Deployment boundary

The target is a private single-host pilot. Run one Uvicorn process per data directory, with a local persistent filesystem. SQLite uses WAL and a single queue consumer. Queued jobs resume after restart. In-flight jobs are marked failed to avoid duplicate cloud requests. The server limits active drafts to two per browser, 40 stored entries per browser and ten queued or running globally. The upload rate limit is process-wide. Back up the database with SQLite’s backup API and keep media in sync.

For access beyond the laptop use a TLS reverse proxy, set PUBLIC_HOST to the exact DNS name and set SECURE_COOKIE=1 and ACCESS_PASSWORD. Keep the app port private. Configure proxy request limits, timeouts, request buffering, disk quotas and access logging appropriate to sensitive video. Allow at least the upload limit plus multipart overhead. Never enable public serving of the data directory. Verify HTTPS camera permissions and deletion on the target devices. Keep FFmpeg and all dependencies patched.

Before a public multi-user launch add account recovery, per-account quotas, isolated media workers with resource limits, external job coordination for multiple replicas, monitored storage and backups, abuse controls, load testing and an independent privacy and security review. A cookie is the only cookbook identity here. No cloud deployment or billing setup is performed by the launcher.
