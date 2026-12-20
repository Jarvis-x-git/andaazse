"""Adapters keep the supplied Colab code independent of the web app's dependencies."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import av
import numpy as np

from .config import ROOT
from .media import extract_gesture_burst
from .models import ClipError
from .recipe import ACTION, COOKING_VOCABULARY_PROMPT, VAGUE, draft, parse_notes


def transcribe(clip, model_name, language):
    from faster_whisper import WhisperModel

    try:
        model = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=4)
    except Exception as exc:
        raise ClipError(
            "The speech model isn't available. Check the first-run download or add timestamped notes."
        ) from exc
    prompt_env = os.getenv("WHISPER_PROMPT", "1").strip()
    initial_prompt = (
        None
        if prompt_env in {"0", "false", "off", ""}
        else (COOKING_VOCABULARY_PROMPT if prompt_env == "1" else prompt_env)
    )
    chunks, _ = model.transcribe(
        str(clip),
        language=None if language == "auto" else language,
        task="translate",
        initial_prompt=initial_prompt,
        vad_filter=True,
        word_timestamps=True,
        condition_on_previous_text=False,
        beam_size=4,
    )
    segments = []
    for chunk in chunks:
        words = chunk.words or []
        if not words:
            if chunk.text.strip():
                segments.append(
                    {"start_s": chunk.start, "end_s": chunk.end, "text": chunk.text.strip()}
                )
            continue
        group = []
        for i, word in enumerate(words):
            if group and word.start - group[-1].end >= 1.5:
                text = "".join(x.word for x in group).strip().rstrip(",;")
                if text:
                    segments.append(
                        {"start_s": group[0].start, "end_s": group[-1].end, "text": text}
                    )
                group = []
            group.append(word)
            if (
                word.word.endswith((".", "?", "!", "।"))
                or (
                    word.word.endswith((",", ";"))
                    and i + 1 < len(words)
                    and ACTION.match(words[i + 1].word.strip())
                )
                or word.end - group[0].start >= 9
                or i == len(words) - 1
            ):
                text = "".join(x.word for x in group).strip().rstrip(",;")
                if text:
                    segments.append({"start_s": group[0].start, "end_s": word.end, "text": text})
                group = []
    return segments


def motion_peaks(clip: Path):
    """Suggest a replay point near vague speech, discounting full-frame camera movement."""
    peaks = []
    prev = None
    next_sample = 0.0
    with av.open(str(clip)) as reader:
        for frame in reader.decode(video=0):
            if frame.time is None or frame.time < next_sample:
                continue
            next_sample = frame.time + 0.18
            small = (
                frame.reformat(width=80, height=60, format="gray").to_ndarray().astype(np.int16)
            )
            if prev is not None:
                delta = np.abs(small - prev)
                center = delta[8:54, 10:70]
                border = np.concatenate([delta[:8, :].ravel(), delta[54:, :].ravel()])
                border_med = float(np.median(delta))
                border_motion = float(border.mean()) if border.size else 0.0
                # Localized hand/pour motion concentrates in center while border stays calmer.
                contrast = float(center.mean() - border_med)
                visible = contrast > 4.0 and contrast > 0.65 * max(1.0, border_motion)
                peaks.append((contrast, round(frame.time, 2), visible))
            prev = small
    return peaks


def enrich_vague_gestures(clip: Path, folder: Path, recipe: dict, duration: float):
    """Detect gesture windows, hand/utensil visibility, and burst frames for vague steps."""
    steps = recipe.get("steps", [])
    sources = recipe.get("sources", [])
    vague_steps = [
        (idx, step)
        for idx, step in enumerate(steps)
        if step.get("source") is not None and VAGUE.search(sources[step["source"]]["quote"])
    ]
    if not vague_steps or not clip.is_file():
        return recipe
    peaks = motion_peaks(clip)
    for idx, step in vague_steps:
        src_idx = step["source"]
        source = sources[src_idx]
        next_start = (
            sources[steps[idx + 1]["source"]]["start"]
            if idx + 1 < len(steps) and steps[idx + 1].get("source") is not None
            else duration
        )
        win_lo = max(0.0, source["start"] - 0.5)
        win_hi = min(duration, max(source["end"] + 2.5, min(next_start, source["end"] + 3.5)))
        nearby = [(v, t, vis) for v, t, vis in peaks if win_lo <= t <= win_hi and t < duration]
        peak_t = source["suggested"]
        visible_hits = [t for v, t, vis in nearby if vis]
        if nearby and max(nearby, key=lambda x: x[0])[0] > 4.0 and visible_hits:
            best = max((item for item in nearby if item[2]), key=lambda x: x[0])
            peak_t = best[1]
            if not source.get("matched"):
                step["moment"] = source["suggested"] = peak_t
                source["motion"] = True
                source["matchKind"] = "motion"
            g_lo = max(win_lo, min(visible_hits) - 0.3)
            g_hi = min(win_hi, max(visible_hits) + 0.5)
            source["gestureVisibility"] = "visible"
        else:
            g_lo = max(win_lo, peak_t - 1.0)
            g_hi = min(win_hi, peak_t + 1.5)
            source["gestureVisibility"] = "unclear"
            if not source.get("gestureEstimate"):
                source["gestureEstimate"] = "Hand or pour may be obscured — please confirm"
        if g_hi - g_lo < 1.2:
            g_lo = max(0.0, peak_t - 0.8)
            g_hi = min(duration, g_lo + 2.0)
        burst = extract_gesture_burst(clip, folder, idx, g_lo, g_hi, duration, count=6)
        source["gestureWindow"] = {
            "start": round(g_lo, 2),
            "end": round(g_hi, 2),
            "peak": round(peak_t, 2),
        }
        if burst:
            source["gestureFrames"] = burst
    return recipe


def _sample_visual_metrics(clip: Path):
    """Sample RGB pan-region visual descriptors with border-stability check."""
    samples = []
    prev_roi = None
    prev_border = None
    next_sample = 0.0
    with av.open(str(clip)) as reader:
        for frame in reader.decode(video=0):
            if frame.time is None or frame.time < next_sample:
                continue
            next_sample = frame.time + 0.45
            arr = (
                frame.reformat(width=96, height=72, format="rgb24")
                .to_ndarray()
                .astype(np.float32)
            )
            roi = arr[12:60, 16:80]
            border = np.concatenate(
                [arr[:10, :, :].reshape(-1, 3), arr[62:, :, :].reshape(-1, 3)]
            )
            r, g, b = roi[:, :, 0], roi[:, :, 1], roi[:, :, 2]
            lum = float((0.299 * r + 0.587 * g + 0.114 * b).mean())
            warmth = float((r - b).mean())
            sat = float(
                (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)).mean()
            )
            dx = np.abs(roi[:, 1:, :] - roi[:, :-1, :]).mean()
            dy = np.abs(roi[1:, :, :] - roi[:-1, :, :]).mean()
            edge = float(dx + dy)
            flicker = float(np.abs(roi - prev_roi).mean()) if prev_roi is not None else 0.0
            border_flicker = (
                float(np.abs(border - prev_border).mean()) if prev_border is not None else 0.0
            )
            prev_roi = roi
            prev_border = border
            samples.append(
                {
                    "t": round(float(frame.time), 2),
                    "lum": lum,
                    "warmth": warmth,
                    "sat": sat,
                    "edge": edge,
                    "flicker": flicker,
                    "border_flicker": border_flicker,
                }
            )
    return samples


def analyze_visual_states(clip: Path, recipe: dict, duration: float):
    """Detect confidence-gated pixel state transitions, filtering camera shake/steam."""
    steps = recipe.get("steps", [])
    sources = recipe.get("sources", [])
    if not steps or not clip.is_file():
        return recipe
    samples = _sample_visual_metrics(clip)
    if len(samples) < 2:
        return recipe
    for step in steps:
        src_idx = step.get("source")
        if src_idx is None:
            continue
        source = sources[src_idx]
        start, end = source["start"], source["end"]
        pre = [s for s in samples if max(0.0, start - 1.5) <= s["t"] <= start + 0.7]
        post = [
            s
            for s in samples
            if max(start + 0.4, end - 0.8) <= s["t"] <= min(duration, end + 2.5)
        ]
        if not pre:
            pre = [min(samples, key=lambda s: abs(s["t"] - start))]
        if not post:
            post = [min(samples, key=lambda s: abs(s["t"] - end))]
        b_sample, a_sample = pre[0], post[-1]
        if a_sample["t"] <= b_sample["t"]:
            continue
        dlum = a_sample["lum"] - b_sample["lum"]
        dwarm = a_sample["warmth"] - b_sample["warmth"]
        dsat = a_sample["sat"] - b_sample["sat"]
        dedge = a_sample["edge"] - b_sample["edge"]
        window_samples = [s for s in samples if start <= s["t"] <= min(duration, end + 1.5)]
        mid_flicker = max((s["flicker"] for s in window_samples), default=0.0)
        border_med = (
            float(np.median([s["border_flicker"] for s in window_samples]))
            if window_samples
            else 0.0
        )
        # Penalize confidence if continuous camera shake/steam disturbs the outer frame.
        stability = max(0.0, min(1.0, 1.0 - max(0.0, border_med - 8.0) / 20.0))
        note = ""
        raw_conf = 0.0
        if dlum >= 18 and (dsat <= -6 or dlum >= 25):
            note = "Pan contents brightened/whitened — check milk or liquid addition"
            raw_conf = min(1.0, abs(dlum) / 35.0)
        elif (dlum <= -15 and dwarm >= 5) or dwarm >= 16:
            note = "Pan contents browned/warmed — check roasting or color shift"
            raw_conf = min(1.0, max(abs(dlum) / 30.0, dwarm / 25.0))
        elif dwarm >= 10 or dsat >= 14:
            note = "Color deepened in the pan — check spice or ingredient bloom"
            raw_conf = min(1.0, max(dwarm, dsat) / 25.0)
        elif dedge <= -6:
            note = "Texture smoothed or softened in the pan"
            raw_conf = min(1.0, abs(dedge) / 14.0)
        elif dedge >= 7:
            note = "Coarser texture or solid ingredients added to the pan"
            raw_conf = min(1.0, dedge / 14.0)
        elif mid_flicker >= 10:
            note = "Active stirring, sizzling, or simmering motion observed"
            raw_conf = min(1.0, mid_flicker / 25.0)
        conf = round(raw_conf * stability, 2)
        min_conf = float(os.getenv("VISUAL_CONF_MIN", "0.55"))
        if note and conf >= min_conf:
            source.setdefault("beforeMoment", b_sample["t"])
            source.setdefault("afterMoment", a_sample["t"])
            source["visualNote"] = note
            source["visualConfidence"] = conf
            if not source.get("caption"):
                source["caption"] = note
    return recipe


def local(folder, options, duration, settings, progress):
    clip = folder / "clip.mp4"
    timings = {}
    t0 = time.monotonic()
    if options["notes"]:
        segments = parse_notes(options["notes"], duration)
        timings["transcribe_ms"] = 0
    else:
        progress("Listening to the cook")
        segments = transcribe(clip, settings.whisper, options["language"])
        timings["transcribe_ms"] = round((time.monotonic() - t0) * 1000)
    progress("Checking gestures and visual shifts near the narration")
    t1 = time.monotonic()
    recipe = draft(
        options["title"],
        segments,
        duration,
        method="notes" if options["notes"] else "cpu",
    )
    timings["draft_ms"] = round((time.monotonic() - t1) * 1000)
    t2 = time.monotonic()
    enrich_vague_gestures(clip, folder, recipe, duration)
    analyze_visual_states(clip, recipe, duration)
    timings["vision_ms"] = round((time.monotonic() - t2) * 1000)
    recipe["metrics"] = timings
    return recipe


def adapt_gpu(run, recipe, duration, title):
    evidence = json.loads((run / "evidence.json").read_text(encoding="utf8"))
    actions = []
    for step in recipe["steps"]:
        flags = step["flags"].copy()
        cues = step["candidate_frames"]
        actions.append(
            {
                "ids": step["speech_ids"],
                "instruction": step["instruction"],
                "flags": flags,
                "cue": "",
                "moment": cues[0]["timestamp_s"] if cues else step["start_s"],
            }
        )
    items = [
        {"name": x["name"][:120], "amount": (x["quantity"] or "")[:80]}
        for x in recipe["ingredients"][:80]
    ]
    result = draft(
        title or recipe["title"],
        evidence["segments"],
        duration,
        evidence["frames"],
        actions,
        items,
        "gpu",
    )
    checks = run / "checks.json"
    if checks.exists():
        result["checks"] = json.loads(checks.read_text(encoding="utf8"))["checks"]
        for check in result["checks"]:
            if check["status"] == "possible conflict":
                for ingredient in result["ingredients"]:
                    if ingredient["name"].lower().endswith(check["ingredient"].lower()):
                        ingredient["amount"] = ""
                for step in result["steps"]:
                    source = result["sources"][step["source"]]
                    if check["ingredient"].lower() in source["quote"].lower():
                        step["instruction"] = (
                            f"Confirm the amount of {check['ingredient']} before continuing. Listen to the original step."
                        )
                        source["flags"].append(
                            f"Spoken {check['generated']} vs on-screen {check['screen']}. Confirm the unit."
                        )
    return result


def gpu(folder, options, duration, settings, progress):
    progress("Running Whisper and Qwen on the GPU")
    output = folder / "gpu"
    args = [
        settings.gpu_python or sys.executable,
        str(ROOT / "ml/inference.py"),
        str(folder / "clip.mp4"),
        "--language",
        options["language"],
        "--out",
        str(output),
    ]
    if settings.ocr:
        args.append("--ocr")
    subprocess.run(
        args,
        env=dict(os.environ, PYTHONUTF8="1"),
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=1800,
    )
    (run,) = (output / "runs").iterdir()
    result = adapt_gpu(
        run,
        json.loads((run / "recipe.json").read_text(encoding="utf8")),
        duration,
        options["title"],
    )
    return enrich_vague_gestures(folder / "clip.mp4", folder, result, duration)
