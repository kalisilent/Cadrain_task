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

base = Path("samples/traces")
image = open_frame(base/"sample.png")
traces = [json.loads((base/name).read_bytes()) for name in ("ocr.json","masked-field.json")]
engine = Engine(compact=True)
try:
    state = review_capture(engine, image, "demo-1", ocr=traces[0], ax=traces[1])
    print(state.status, state.regions, state.upload_allowed)
finally:
    engine.close()
```

Omitting the callback is a dry run. Pass `local_review=show_draft` for a trusted function taking an image and a dictionary of drafts. For plain text use `review_text(engine, text, local_review=show_text)` with a one-argument callback. Omit OCR to run native OCR.

The supplied sample traces already have a capture-time pixel digest. The host, file command and evaluation command require a matching frame ID and digest on each external trace. They also check crop proportions and coordinate bounds. Older external traces without a digest need to be captured again. The digest hashes the ASCII header `RGB {width} {height}\n` followed by the original row-major RGB bytes with SHA-256. Use the helper in [redact.py](../src/redact.py) at capture time. Keep digests local.

## What can still go wrong

A matching digest cannot tell whether the host supplied the right trace in the first place. For an empty secure control the engine covers the field and checks for copies of words already present in OCR inside that field. It never queries the protected value. Incorrect or missing OCR can leave copies visible. Coordinates from another display, scrolling and nested screenshots need real validation. A server should never interpret the presence of output files as permission to ingest them.
