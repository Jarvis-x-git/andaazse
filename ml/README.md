# Andaaz Se | ML handoff

Copy this entire ml folder into the team repository beside the backend. Keep directory names intact. Run commands from the repository root.

## Try the model on CPU

With Python 3.10+ and no extra packages, run

    python ml/src/align.py ml/data/sample_input.json

Expect one candidate and one unmatched segment. Compare with ml/results/sample_matches.json. This tests the trained matcher with example descriptions. No video, downloads or retraining are needed.

## For the backend teammate

Use ml/results/recipe.json as a sample response during development. Open ml/results/recipe.html locally for the Suji Halwa example. Review quantities before use. The separate checks.json flags a possible tbsp/tsp discrepancy for flour. OCR never overwrites the recipe.

    from ml.inference import generate_recipe

    recipe = generate_recipe("cooking.mp4", language="hi", output_dir="ml/outputs/demo1")
    print(recipe["steps"])

The call blocks and returns a Python dictionary. Use a new output directory for each job. Omitting it discards temporary files after returning the dictionary. Keep outputs if displaying frames. File errors and subprocess failures raise exceptions. Run GPU jobs in a worker. No web server is included.

## Run a new clip

Use a CUDA GPU with compatible PyTorch and torchvision, FFmpeg and ffprobe on PATH, and internet access for initial multi-GB model downloads. Use a video with speech up to 120 seconds. For optional OCR install Tesseract with English data on PATH and add --ocr.

    python -m pip install -r ml/requirements.txt
    python ml/inference.py cooking.mp4 --language hi --out ml/outputs/demo2

Choose hi, en or auto. Find recipe.json, recipe.html, frames and Andaaz_V2.zip under ml/outputs/demo2/runs/<clip_id>/. OCR writes checks.json alongside the ZIP. The GPU environment has not been verified for this handoff.

## What is included

- models/model.json contains trained logistic regression weights and the acceptance threshold.
- src/video.py uses Whisper small and Qwen2.5-VL-3B-Instruct. align.py scores matches. generate.py uses Qwen2.5-3B-Instruct. ground.py checks evidence and renders the result. ocr.py checks yellow labels.
- notebooks/training.ipynb contains the original embedded training code and feature data. Run sections 1–3 in Colab to reproduce the benchmark. The other two notebooks preserve the original V2 and OCR workflows. These are snapshots with embedded code. Update the Python scripts for runtime changes.
- results/RESULTS.md explains the archived metrics. English subtitle-to-step top-1 was 83.0% on 414 test windows. Raw Hindi top-1 was 18.5% on 27 windows. These scores measure matching only. End-to-end recipe accuracy remains unmeasured.
- data/DATA.md documents the training sources. Review redistribution terms and permission for the sample frames embedded in the HTML before public release.

The runtime model, benchmark metrics and predictions come directly from the supplied Colab training export. The original notebooks retain their embedded snapshots. Use ml/models/model.json for the exported weights.
