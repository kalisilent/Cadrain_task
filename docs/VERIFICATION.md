# Verification report · 22 December 2026

**Scope.** Local Windows x64 CPU evaluation using Python 3.13 and fictional inputs. This review covers the demo and evaluation paths. It does not establish production safety, commercial clearance or Mac compatibility.

For the subsequent round of testing, see the [24 December recheck](RECHECK.md). The counts below describe the earlier build.

## Acceptance checks

| Check | Result |
|---|---|
| Local Git clone into a fresh directory containing a space | Standard-library review succeeded without site packages |
| Fixture integrity | 532 PNGs checked against the committed digest list |
| Windows trial install | The matching ZIP provided six wheels and Nano v3. The fresh compact environment passed ten boundary tests and exported the sample mail draft |
| Compact profile test discovery | 24 tests passed. The 25 tests in the Presidio-dependent suite were skipped as intended |
| Full dependency snapshot | Fresh virtual environment installed from the Windows requirements. pip check found no broken requirements |
| Full profile test discovery | All 49 tests passed, including native OCR, geometry, text rules, refusal paths and scoring |
| Language model setup | The pinned download completed, matched the expected model digest and processed the text sample. The clone also ran full screenshot inference with staged local weights |
| Interactive review | Both profiles passed an offscreen Tk run on four fixtures, including original reveal, zoom, undo, manual correction, unchanged-image refusal, saving and shutdown |
| Windows controls | Both profiles covered the sensitive controls, removed the fictional reference and rejected the stale pair |
| CLI | Plain text, image-only and combined inputs were exercised. Omitting --include-text suppressed companion text. A stale frame produced no output |
| Scoring | The independent standard-library recount and the raster scorer agreed on the key counts. Raster replay reproduced every saved summary field for full and compact |
| Small generator smoke run | Two train, two validation and two test screens rendered and packed with 12, 8 and 21 annotations respectively |
| Recording | Local Chromium checked the HTML at 1366 and 390 pixels. No live inference occurs in the page |

## Fresh inference on all 500 screens

A separate full Windows run processed 500/500 screenshots with no withheld frames. All 500 ordered lists of painted rectangles matched the earlier full run. Compare [recorded masks](../results/full/masks.jsonl) with [fresh masks](../results/recheck/masks.jsonl). Timings differ. The [fresh summary](../results/recheck/summary.json) measured a warm median of 1,067 ms and a 95th percentile of 1,543 ms. The earlier comparison measured 893 and 1,392 ms. Other work overlapped these runs.

The result remained 362/450 complete sensitive screens, 67/450 with an entirely untouched field and 22/50 clean screens masked. The repeated run tests consistency on a known corpus. It does not add 500 independent observations.

## What to test next

Use one consented real workflow on a controlled device. Verify that Recall supplies synchronised boxes, roles and frame identities. Compare the same inputs with and without trusted field hints. Score image and text leakage separately, include clean controls, and agree on what to discard. Measure sustained load, power and memory before considering continuous use.

The checks used a fresh environment on the same Windows computer. No other Windows device, Mac hardware or hosted CI runner was available for this verification. The training job was not repeated. A tokenizer warning about an undefined model maximum can appear in full mode. The detector independently processes text in overlapping character windows. The warning did not prevent the tested runs from completing.
