# Data card | YouCook2 subtitle-to-step matching

## Sources

- Zhou, Xu and Corso, “Towards Automatic Learning of Procedures from Web Instructional Videos”, AAAI 2018. Original dataset https://youcook2.eecs.umich.edu/
- Temporal annotations retrieved via https://github.com/simon-ging/coot-videotext/blob/master/annotations/youcook2/youcookii_annotations_trainval.json
- Subtitle URLs from https://huggingface.co/datasets/TornadoLabs/youcook2 via metadata.jsonl. Review the source terms and attribution requirements before redistributing or using commercially. Authors and uploaders retain rights. This package includes derived numerical features and provenance, no raw subtitles, videos or annotation texts.
- Optional inference dependencies https://github.com/openai/whisper and https://huggingface.co/Qwen/Qwen2.5-VL-3B-Instruct. Check their model terms before deploying. Document AI assistance and data sources in your submission.

## How a training row is made

Sample available subtitle IDs with seed 42. Keep English VTT files. Drop very short caption refresh cues, strip tags, suppress repeated rolling text, and deduplicate by exact cleaned transcript hash. Use the midpoint of each subtitle cue to assign speech to the human-annotated time interval. Skip speech with fewer than three retained tokens, and steps with no alternatives. Each retained query is one window of subtitles.

The target is 1 for the corresponding human step description and 0 for up to two preceding and two following nonoverlapping steps in the same video. Exclude identical normalized alternative descriptions. These are weak labels. Repetition, narration delays, inaccurate subtitles and timing errors can produce noisy targets. The model never sees the IDs, raw times or order as features. It receives 11 numeric features covering word and character trigram cosine similarity, coverage, overlap, length and word order. The hand-built normalization dictionary includes a few Hindi spellings. The main evaluation uses English-tagged data.

Official training videos are partitioned by a stable SHA-256 hash into train and development. Official validation videos serve as this experiment's held-out test split. This is not an official benchmark test result. Duplicate video IDs cannot cross splits. Similar recipes or presenters may still occur across splits.

## Metrics

Logistic regression trained on standardized features. Pick C by development average precision and choose the development cutoff maximizing pair F1. Fold scaling into JSON weights. Top-1 measures the fraction of queries whose highest scoring step is correct before applying the cutoff, with fractional credit for ties. Random top-1 averages 1 / candidate count. Word cosine uses the same candidates without fitting. Pair precision, recall and F1 apply the cutoff to each individual pair. Queries with zero or multiple positives are excluded only from top-1.

The benchmark supplies true speech-window boundaries, human step descriptions and one positive per query. Live recordings use automatic segments and imperfect frame descriptions, often without a matching frame. The results cannot be used as end-to-end recipe accuracy, Hindi accuracy or proof of no-match detection. No raw pixel or audio model was trained. No fine-tuning of an LLM is claimed.

## Additional language check

data/hi_pairs.csv and data/hi_videos.csv are separate diagnostic files. These VTT files have a Hindi language tag. Some contain English speech rendered phonetically in Devanagari. The sample is too small for reliable conclusions. No videos from this group enter model fitting or cutoff selection. This check passes raw text directly to the scorer, without the optional translation step. It cannot evaluate the GPU pipeline. Run python compare.py data/hi_pairs.csv model.json to reproduce the diagnostic. For optional source reconstruction also run python fetch.py 250 data/hi_videos.csv before prepare.py.
