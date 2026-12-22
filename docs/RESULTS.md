# What the numbers mean

The primary question is whether **all sensitive fields on a screen** were covered. The same 500 previously inspected synthetic frames were used for both profiles. Each profile produced 500 mask records with zero processing failures. The scorer examines mask proposals before the export guard. A clean screen with no masks counts as clean even though the file wrapper withholds unchanged output.

| Windows CPU metric | Full | Compact |
|---|---:|---:|
| Every private rectangle covered | 362/450 | 283/450 |
| At least one whole field untouched | 67/450 | 148/450 |
| Incomplete coverage with no entirely missed field | 21/450 | 19/450 |
| Fully covered rectangles | 4,066/4,175 | 3,910/4,175 |
| Entirely untouched rectangles | 79 | 219 |
| Partly covered rectangles | 30 | 46 |
| Clean screens with any unwanted mask | 22/50 | 22/50 |
| Unlabelled pixels hidden | 1.85% | 1.76% |
| Every changed text pixel covered on paired positives | 18/22 | 15/22 |
| Warm median and 95th percentile | 893 and 1,392 ms | 574 and 774 ms |

A partial rectangle may expose only an empty margin. Conversely, an IoU match at 0.30 can leave readable text. The paired check compares renders with and without the sensitive text and looks for changed pixels outside the final masks. The 22 positive pairs are a subset. The other two available pairs are clean. These tests cannot find unlabelled data.

The timing runs overlapped on one Windows PC. Timings exclude model setup, the first frame, disk input and scoring. The separate peak-memory probe recorded 1,560 MiB for full and 215 MiB for compact, excluding the OCR process. [CPU](../results/training/best.CPUExecutionProvider.json) and [DirectML](../results/training/best.DmlExecutionProvider.json) model-only medians were 191 and 117 ms over ten validation images after two warm-ups. Providers and runtime versions differed. These measurements exclude OCR and language inference.

## Where the full model lost coverage

| Field | Fully covered | Totally missed |
|---|---:|---:|
| Channel | 316/350 | 31 |
| Secret | 331/350 | 12 |
| Repository | 337/350 | 11 |
| Handle | 440/450 | 10 |
| Company | 417/425 | 5 |
| Identifier | 318/325 | 4 |
| Address | 419/425 | 3 |
| Date | 422/425 | 2 |
| Person | 197/200 | 1 |
| Phone | 247/250 | 0 |
| URL | 347/350 | 0 |
| Email | 275/275 | 0 |

[Screen 11](../data/screens-3000-500-500/test/test-00010.png) illustrates a missed channel. Compare the [masked crop](images/miss.png). An average across fields can obscure the effect of one unmasked secret.

## Separate diagnostics

- The [credential replay](../results/credentials.json) covered all marked text pixels on 24/24 sensitive screens. It fully covered 20/24 rectangles and masked 5/12 clean screens. These examples guided fixes.
- The [full](../results/full/probes.json) and [compact](../results/compact/probes.json) focused checks include 20 private fields and six clean controls. Full covered 20/20 positive text and image targets. Compact missed the name and covered 19/20. Both masked one clean image. Python network hooks saw no attempted connections, DNS lookups or sends. Native and child-process traffic was outside the hooks.
- Marking every target sensitive with exact host-provided boxes is a favourable diagnostic. That is different from recognising them automatically. The 500-frame comparison used no accessibility hints.

## Audit the evidence

Open the [annotations](../data/screens-3000-500-500/test/annotations.json), [full predictions](../results/full/masks.jsonl), [compact predictions](../results/compact/masks.jsonl) and [replay code](../tests/replay.py). Follow the [run guide](RUN.md). The no-dependency review independently measures the area of the union of masks inside every target. The original raster scorer also checks changed pixels, IoU matching and timing summaries.
