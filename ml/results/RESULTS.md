# Results • English subtitle-to-step alignment

| Split | Videos | Candidate pairs | Speech windows |
|---|---:|---:|---:|
| train | 148 | 4300 | 1023 |
| dev | 29 | 867 | 206 |
| test | 60 | 1725 | 414 |

The fitted model ranked the correct description first for 83.0% of test windows, compared with 81.3% for word cosine and 25.1% expected for random choice. This is a difference of 1.7 percentage points over word cosine on this subset. No statistical significance claim is made. The best candidate can still fall below the acceptance threshold.

| Pair metric | Held-out score |
|---|---:|
| Precision | 73.0% |
| Recall | 66.7% |
| F1 | 69.7% |
| Average precision | 77.5% |

## Separate raw Hindi-tagged check

5 additional videos, 27 speech windows. Top-1 was 18.5% with expected random selection at 25.6%. Pair F1 was 0.0%. Do not rely on direct Hindi-to-English lexical matching. Evaluate speech translation and visual descriptions on your own videos before demo use.

## What to show your team

The classifier ranks human step descriptions from real subtitle windows with known step boundaries. It does not evaluate ASR, frame captioning, ingredient measurement or the quality of a final recipe. See ../data/DATA.md for candidate construction and sources. Check predictions.csv to inspect individual errors.
