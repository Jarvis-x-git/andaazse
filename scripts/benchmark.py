"""Golden-clip and weighed-quantity evaluation harness for Andaaz Se.

Run:
    python -m scripts.benchmark
    python -m scripts.benchmark --manifest path/to/weighed_clips.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

from backend.recipe import draft, normalize_ingredient_name

GOLDEN_CASES = [
    {
        "name": "gajar_halwa_thoda_sa",
        "segments": [
            {"start_s": 0.0, "end_s": 2.5, "text": "Kadhai mein thoda sa ghee daalo"},
            {
                "start_s": 2.5,
                "end_s": 6.0,
                "text": "2 cups grated gajar daalo jab tak naram na ho jaye",
            },
            {"start_s": 6.0, "end_s": 9.0, "text": "1 cup doodh milao aur ubalo"},
        ],
        "frames": [
            {"timestamp_s": 1, "frame_key": "f1.jpg", "description": "Adding ghee to pan"},
            {"timestamp_s": 4, "frame_key": "f4.jpg", "description": "Softening carrots in pan"},
            {"timestamp_s": 7, "frame_key": "f7.jpg", "description": "Pouring milk and boiling"},
        ],
        "expect_vague_step": 0,
        "expect_ingredients": {"ghee": "", "carrots": "2 cups", "milk": "1 cup"},
        "expect_allergen": "dairy",
    },
    {
        "name": "dal_tadka_hinglish",
        "segments": [
            {
                "start_s": 0.0,
                "end_s": 3.0,
                "text": "Hot oil mein 1 tsp jeera aur chutki bhar hing daalo",
            },
            {
                "start_s": 3.0,
                "end_s": 6.5,
                "text": "Pyaaz aur tamatar bhuno until golden brown",
            },
        ],
        "frames": [
            {
                "timestamp_s": 1,
                "frame_key": "f1.jpg",
                "description": "Tempering cumin in hot oil",
            },
            {
                "timestamp_s": 5,
                "frame_key": "f5.jpg",
                "description": "Roasting chopped onions and tomatoes",
            },
        ],
        "expect_vague_step": 0,
        "expect_ingredients": {"oil": "", "cumin seeds": "1 tsp", "asafoetida": ""},
        "expect_hazard": "splatter",
    },
    {
        "name": "hallucination_guard_unit_swap",
        "segments": [{"start_s": 0.0, "end_s": 3.0, "text": "Add 2 tsp haldi"}],
        "frames": [],
        "actions": [{"ids": [0], "instruction": "Add 2 tbsp turmeric."}],
        "expect_ingredients": {"turmeric": "2 tsp"},
        "expect_guarded": True,
    },
]


def _extract_grams(text: str) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:g|grams?)\b", text, re.I)
    return float(m[1]) if m else None


def run_benchmark(manifest_path: Path | None = None) -> dict:
    vague_expected = 0
    vague_flagged = 0
    guard_expected = 0
    guard_passed = 0
    ing_total = 0
    ing_correct = 0
    align_total = 0
    align_matched = 0
    safety_expected = 0
    safety_detected = 0

    for case in GOLDEN_CASES:
        res = draft(
            case["name"],
            case["segments"],
            20.0,
            case["frames"],
            actions=case.get("actions"),
        )
        if "expect_vague_step" in case:
            vague_expected += 1
            flags = res["sources"][case["expect_vague_step"]]["flags"]
            if any("Check the gesture" in f for f in flags):
                vague_flagged += 1
        if case.get("expect_guarded"):
            guard_expected += 1
            flags = res["sources"][0]["flags"]
            if (
                any("missing" in f.lower() for f in flags)
                and "2 tbsp" not in res["steps"][0]["instruction"]
            ):
                guard_passed += 1
        got_ing = {normalize_ingredient_name(x["name"]): x["amount"] for x in res["ingredients"]}
        for k, v in case.get("expect_ingredients", {}).items():
            ing_total += 1
            if got_ing.get(k) == v:
                ing_correct += 1
        if case["frames"]:
            for src in res["sources"]:
                align_total += 1
                if src["matched"]:
                    align_matched += 1
        if "expect_allergen" in case:
            safety_expected += 1
            if any(case["expect_allergen"] in f.lower() for f in res.get("safetyFlags", [])):
                safety_detected += 1
        if "expect_hazard" in case:
            safety_expected += 1
            if any(case["expect_hazard"] in f.lower() for f in res.get("safetyFlags", [])):
                safety_detected += 1

    report = {
        "golden_cases": len(GOLDEN_CASES),
        "confirm_flag_recall": round(vague_flagged / max(1, vague_expected), 3),
        "hallucination_guard_rate": round(guard_passed / max(1, guard_expected), 3),
        "ingredient_accuracy": round(ing_correct / max(1, ing_total), 3),
        "frame_alignment_rate": round(align_matched / max(1, align_total), 3),
        "safety_detection_rate": round(safety_detected / max(1, safety_expected), 3),
    }

    if manifest_path and manifest_path.is_file():
        rows = json.loads(manifest_path.read_text(encoding="utf8"))
        errors = []
        for row in rows:
            est = _extract_grams(row.get("gesture_estimate", ""))
            truth = row.get("ground_truth_grams")
            if est is not None and isinstance(truth, (int, float)):
                errors.append(abs(est - float(truth)))
        report["weighed_clips"] = len(rows)
        report["weighed_mae_grams"] = round(sum(errors) / len(errors), 2) if errors else None

    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=None)
    args = parser.parse_args()
    report = run_benchmark(args.manifest)
    print(json.dumps(report, indent=2))
    if (
        report["confirm_flag_recall"] < 1.0
        or report["hallucination_guard_rate"] < 1.0
        or report["ingredient_accuracy"] < 0.9
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
