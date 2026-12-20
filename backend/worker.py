import json
import logging
import shutil
import threading
import time
from contextlib import contextmanager

from .aws import aws
from .engines import gpu, local
from .media import normalize
from .models import ClipError, Edit

log = logging.getLogger(__name__)


def process(store, settings, job):
    key = job["id"]
    folder = store.clips / key
    options = json.loads(job["request"])
    options.update(title=job["title"])
    t_start = time.monotonic()
    engine = "cpu" if options["notes"] else settings.engine

    def progress(phase):
        store.phase(key, phase)

    try:
        progress("Preparing the video")
        t_norm = time.monotonic()
        if (folder / "clip.mp4").is_file() and not (folder / "upload").is_file():
            import av

            with av.open(str(folder / "clip.mp4")) as video:
                duration = round((video.duration or 0) / av.time_base, 3)
                has_audio = bool(video.streams.audio)
        else:
            duration, has_audio = normalize(folder)
        normalize_ms = round((time.monotonic() - t_norm) * 1000)
        if not has_audio and not options["notes"]:
            raise ClipError("This clip has no audio. Add timestamped notes to make a recipe.")
        if engine == "cpu" and not options["title"]:
            options["title"] = "Family recipe"
        recipe = {"gpu": gpu, "cpu": local, "aws": aws}[engine](
            folder, options, duration, settings, progress
        )
        recipe["frames"] = len(list(folder.glob("frame_*.jpg")))
        metrics = dict(recipe.get("metrics") or {})
        metrics["normalize_ms"] = normalize_ms
        metrics["total_ms"] = round((time.monotonic() - t_start) * 1000)
        recipe["metrics"] = metrics
        Edit(
            revision=1,
            title=recipe["title"],
            ingredients=recipe["ingredients"],
            steps=recipe["steps"],
        )
        shutil.rmtree(folder / "gpu", ignore_errors=True)
        (folder / "speech.wav").unlink(missing_ok=True)
        store.finish(key, recipe)
        log.info(
            json.dumps(
                {
                    "event": "job_finished",
                    "job": key[:8],
                    "engine": engine,
                    "steps": len(recipe["steps"]),
                    "metrics": metrics,
                }
            )
        )
    except ClipError as exc:
        store.finish(key, error=str(exc))
        log.info(json.dumps({"event": "job_rejected", "job": key[:8], "engine": engine}))
    except Exception as exc:
        attempts = int(job.get("attempts") or 1)
        transient = isinstance(exc, (TimeoutError, ConnectionError, OSError))
        if transient and attempts < 2 and (folder / "clip.mp4").is_file():
            delay = 2 * attempts
            store.requeue(key, delay, f"Retrying step ({attempts}/2)")
            log.warning(
                json.dumps(
                    {
                        "event": "job_retry",
                        "job": key[:8],
                        "engine": engine,
                        "attempt": attempts,
                        "error": type(exc).__name__,
                    }
                )
            )
            return
        # Third-party errors sometimes embed transcripts, local paths or signed URLs.
        log.error(
            json.dumps(
                {
                    "event": "job_failed",
                    "job": key[:8],
                    "engine": engine,
                    "error": type(exc).__name__,
                    "total_ms": round((time.monotonic() - t_start) * 1000),
                }
            )
        )
        store.finish(
            key,
            error="Processing failed. Check the engine setup or try a timestamped transcript.",
        )


@contextmanager
def worker(store, settings):
    stop = threading.Event()

    def work():
        next_cleanup = 0
        while not stop.is_set():
            try:
                if time.monotonic() >= next_cleanup:
                    store.expire(settings.days)
                    next_cleanup = time.monotonic() + 3600
                job = store.claim()
                if job:
                    process(store, settings, job)
                else:
                    stop.wait(0.4)
            except Exception:
                log.exception("Queue unavailable")
                stop.wait(2)

    thread = threading.Thread(target=work, name="recipe-worker", daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=5)
