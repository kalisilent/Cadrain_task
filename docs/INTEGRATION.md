# From a Recall capture to local review

The proposed boundary is [src/recall.py](../src/recall.py). Cadrian would provide the adapter for its real trace format. The desktop reviewer currently uses native OCR and vision. The [field experiment](../src/fields_demo.py) separately exercises the accessibility path.

## One capture

1. Capture a single upright RGB image and assign a unique nonempty frame ID. Associate OCR and accessibility metadata at capture time. Compute `pixel_id(image)` on the original crop once and store it with each trace. Never relabel stale metadata to make it pass.
2. Use a width, height and optional desktop origin for that crop. Use left, top, right, bottom boxes with exclusive right and bottom edges. Clip at the host. Use separate lines for separate values and an empty string for a protected control whose value must never be read.
3. Send the frame to one reusable Engine. A callback may display drafts in a trusted on-device interface. Keep its contents out of logs, queues and telemetry. The returned decision contains only a status and count. The upload flag is always false.
4. Withhold invalid inputs, processing failures and unchanged images. For changed drafts, inspect the pixels and every text stream separately. The PNG review window does not edit a text sidecar.

Example usage from a Python host with src on its module path, after installing the compact trial. Here the association is known because the image and the two traces come from one fictional example.

```python
from pathlib import Path
import json
from recall import review_capture
from run_local import Engine, open_frame
from recall import pixel_id

base = Path("samples/traces")
image = open_frame(base/"sample.png")
traces = [json.loads((base/name).read_bytes()) for name in ("ocr.json","masked-field.json")]
for trace in traces:
    trace["pixel_id"] = pixel_id(image)
engine = Engine(compact=True)
try:
    state = review_capture(engine, image, "demo-1", ocr=traces[0], ax=traces[1])
    print(state.status, state.regions, state.upload_allowed)
finally:
    engine.close()
```

Omitting the callback is a dry run. Pass `local_review=show_draft` for a trusted function taking an image and a dictionary of drafts. For plain text use `review_text(engine, text, local_review=show_text)` with a one-argument callback. Omit OCR to run native OCR. The low-level file CLI requires matching frame IDs for external traces but trusts that association. Only the host interface additionally checks pixel digests and crop proportions.

## What can still go wrong

A matching digest cannot tell whether the host supplied the correct trace in the first place. Empty secure fields cover a location only. Repeated explicit sensitive values can propagate across streams, but a corrupted copy can escape. Coordinates from another display, anisotropic scaling, scrolling and nested screenshots need real validation. A server should never interpret the presence of output files as permission to ingest them.
