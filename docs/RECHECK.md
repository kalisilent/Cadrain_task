# From the original request to the demo

24 December 2026 · Windows x64 · CPU · Python 3.13

**Recommendation for Cadrian** — Try the prototype with a person checking the result on the same device. Keep automatic transfer disabled. The most important unresolved issue is a readable private field surviving alongside other successful masks.

## 1. Can we use the model?

The [Screenpipe checkpoint](https://huggingface.co/screenpipe/pii-image-redactor) carries a noncommercial restriction. This project uses independent training data and starts from [RF-DETR Nano and Small detection models](https://roboflow.com/model-licenses/rf-detr) listed under Apache 2.0. The full text path adds [GLiNER Small v2.5](https://huggingface.co/gliner-community/gliner_small-v2.5), [DeBERTa v3 Small](https://huggingface.co/microsoft/deberta-v3-small) and [Presidio](https://github.com/microsoft/presidio/blob/main/LICENSE). See [notices and archive hashes](NOTICES.md) for the distribution review. Fine-tuning alone does not give Cadrian exclusive rights to upstream components.

The [ScreenLeak benchmark data](https://github.com/screenpipe/screenleak/blob/main/LICENSE-DATA) carry separate CC BY 4.0 terms. Its synthetic screens, label taxonomy and scoring differ from this evaluation. No head-to-head comparison was run. The [WebPII card](https://huggingface.co/datasets/WebPII/webpii) lists mixed terms. In a small local inspection of 40 previews, related empty and filled variants sometimes shared the same annotated boxes. That distinction matters when scoring visible text. The [VisualLeakBench paper](https://arxiv.org/abs/2606.07595) alone did not establish dataset reuse rights. None of these datasets supplied training images or teacher predictions.

## 2. What must Recall protect?

The same detail can appear in the image, the words read from the image and the app's description of a control. Covering the image alone can leave a readable text copy. The [host interface](INTEGRATION.md) takes a single capture and prepares both kinds of draft locally. The host must associate its own control data at capture time. A trusted callback can display the drafts. The returned decision never authorises upload.

## 3. Was the test set in the training archive?

The original GPU input contained only train and validation. Across those files and the published test set, 4,000 PNG files had distinct SHA-256 digests. All image dimensions, label mappings and box bounds passed. These checks cannot detect similar layouts or prove the labels are complete.

| Split | Images | Clean | Private boxes |
|---|---:|---:|---:|
| Training | 3,000 | 300 | 27,208 |
| Validation | 500 | 50 | 4,360 |
| Test | 500 | 50 | 4,175 |

Run `python -I -S tests/check_data.py` for the public split. With the original local archive, append `--archive path/to/synthetic.zip` to repeat the cross-split check. The archive stays outside Git.

## 4. Did conversion change the predictions?

The [export test](../src/parity.py) loads the trained PyTorch checkpoint and its ONNX export on CPU. At the deployed 0.75 threshold the decoder produced **54 identical rectangles on 12 validation images**, including rounding to original image coordinates. The [per-image results](../results/training/nano3-runtime.parity.json) also retain the earlier 0.30 diagnostic. This checks the export on a sample. The training job was not repeated. [Training recipe](MODEL.md) and [provider timings](RESULTS.md) are separate.

## 5. Which privacy failures changed?

| Reproduced on fictional inputs | Behaviour after the fix |
|---|---|
| The password control had no value, and the same words appeared elsewhere | Check words already in the OCR inside the protected box and mask matching copies in text and pixels. Never fetch the password from the control. |
| A credential appeared on the line after its label or was repeated in a note | Cover the assignment and search for case-insensitive copies of values at least four characters long. This can hide innocent uses of the same word. |
| An invisible character split an email | Check both original and cleaned input, then map hits to original character positions. |
| A file used the right frame ID with different pixels | Require the original digest on supplied traces and reject mismatches before writing drafts. Recapture legacy traces that lack a digest. |
| Transparent PNGs could be scored differently from the viewer | Composite onto white consistently when loading images and reference renders. |

The [regression cases](../tests/test_privacy.py) also reproduce the README comparison pixel for pixel using saved Windows traces and the compact rules. A different spelling, a missing OCR word or an unmarked field can still escape.

## 6. How well did the detector work?

On the known synthetic benchmark, full mode covered every labelled rectangle on **362 of 450 sensitive screens**. Of the other 88, 67 had an entirely untouched field and 21 had only partial misses. It also masked 22 of the 50 clean screens. Compact covered 283 of 450 sensitive screens. The [breakdown by field](RESULTS.md) shows that channel names accounted for 31 completely missed rectangles, followed by 12 secrets.

Development included inspection of these screens. The 500-screen benchmark has no accessibility hints. The extra field example demonstrates a possible improvement on one form. Neither result estimates performance on customer screens.

On 24 December, a new full Windows inference pass processed all 500 frames with zero processing failures. Every ordered list of painted rectangles matched the [recorded full run](../results/full/masks.jsonl). Only timing fields changed. The warm median was 983 ms and the 95th percentile was 3,175 ms while other tests ran on the same machine. These are repeat observations on the same inputs. Compact results were rescored from saved predictions.

Both profiles also ran [26 focused cases](../tests/acceptance_audit.py) with fresh native OCR. The full profile covered the 20 private targets in plain text and pixels. Compact missed a name. Supplying exact field boxes covered all 20 targets in both modes. Both placed an unwanted mask on one of six clean controls. The Python socket hooks observed no network attempts. They do not monitor native components or child processes.

## 7. What can a reviewer run?

Start with [the two-minute check and form comparison](../README.md#check-the-project-in-two-minutes). The GitHub workflow checks the public data, portable tests and recorded metrics. The [Windows trial](RUN.md) adds fresh inference, control capture and manual corrections. Use the current checkout with the pinned model archive. The [earlier verification report](VERIFICATION.md) records the baseline.

| Local check on 24 December | Outcome |
|---|---|
| Full Windows environment | 56 tests passed |
| Fresh checkout in a path containing a space | Installed the pinned trial offline, processed the sample, ran both README form commands and reproduced the three sets of saved summaries |
| Compact environment | 31 tests passed and 25 requiring Presidio were skipped |
| Windows GUI and controls in both profiles | Offscreen tests passed for the four review examples, manual correction, save, shutdown and stale-frame refusal |

## Next experiment with Cadrian

Ask for one authorised local workflow and a description of how Recall supplies frame IDs, roles, boxes and text. Compare the same screens with and without field metadata. Include a clean control, a repeated value and a scrolled form. Record counts of visible private words, readable text copies and unnecessary masks. Keep originals on the device. Reserve a new set of layouts before tuning again.

The real Recall adapter, Mac and CoreML execution, sustained capture performance, commercial distribution review and an independent real-world evaluation remain open.
