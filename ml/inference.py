"""Local ML entry point. Run each stage in its own process to release GPU memory."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent

def generate_recipe(video_path, language="auto", *, output_dir=None, ocr=False):
    """Return the V2 recipe dict. Pass a new output directory to retain evidence."""
    video = Path(video_path).resolve(strict=True)
    if not video.is_file() or language not in ("auto", "hi", "en"):
        raise ValueError("Provide a video file and language auto, hi or en")
    if output_dir is None:
        if ocr:
            raise ValueError("Set output_dir to keep the separate OCR report")
        with TemporaryDirectory() as temp:
            return generate_recipe(video, language, output_dir=Path(temp)/"job")
    work = Path(output_dir).resolve()
    work.mkdir(parents=True, exist_ok=False)

    def run(script, *args):
        subprocess.run([sys.executable, str(ROOT/"src"/script), *map(str,args)],
                       cwd=work, env=dict(os.environ, PYTHONUTF8="1"), check=True)

    run("video.py", video, language)
    folder, = (work/"runs").iterdir()
    run("generate.py", folder)
    run("ground.py", folder)
    if ocr:
        run("ocr.py", folder)
    return json.loads((folder/"recipe.json").read_text(encoding="utf8"))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("--language", choices=["auto","hi","en"], default="auto")
    parser.add_argument("--out", required=True, help="New directory for this run")
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args()
    generate_recipe(args.video, args.language, output_dir=args.out, ocr=args.ocr)
    print(next(Path(args.out).glob("runs/*/recipe.json")))
