import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
# Use the ordinary HTTPS downloader on campus networks and behind proxies.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
MAX_BYTES = int(os.getenv("MAX_MB", "250")) * 1024 * 1024
MAX_SECONDS = int(os.getenv("MAX_SECONDS", "600"))


@dataclass(frozen=True)
class Settings:
    data: Path = Path(os.getenv("DATA_DIR", ROOT / "var")).resolve()
    engine: str = os.getenv("ENGINE", "cpu")
    whisper: str = os.getenv("WHISPER_MODEL", "base")
    secure: bool = os.getenv("SECURE_COOKIE") == "1"
    password: str = os.getenv("ACCESS_PASSWORD", "")
    region: str = os.getenv("AWS_REGION", "us-east-1")
    bucket: str = os.getenv("TRANSCRIBE_BUCKET", "")
    model: str = os.getenv("BEDROCK_MODEL_ID", "")
    days: int = int(os.getenv("RETENTION_DAYS", "30"))
    gpu_python: str = os.getenv("GPU_PYTHON", "")
    ocr: bool = os.getenv("GPU_OCR") == "1"
    host: str = os.getenv("PUBLIC_HOST", "")

    def __post_init__(self):
        if self.engine not in {"cpu", "gpu", "aws"}:
            raise ValueError("ENGINE must be cpu, gpu or aws.")
        if not 1 <= self.days <= 365:
            raise ValueError("Choose 1 to 365 days for retention.")
        if self.engine == "aws" and not (self.bucket and self.model and self.password):
            raise ValueError("Set TRANSCRIBE_BUCKET, BEDROCK_MODEL_ID and ACCESS_PASSWORD.")
        if self.host and not (self.secure and self.password):
            raise ValueError("PUBLIC_HOST requires SECURE_COOKIE=1 and ACCESS_PASSWORD.")
