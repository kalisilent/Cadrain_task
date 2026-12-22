"""Review the recorded predictions and run the compact text rules. Standard library only."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "src"))
from detect import CompactDetector

DATA = ROOT / "data/screens-3000-500-500"


def require(test, message):
    if not test:
        raise ValueError(message)


def coverage(target, masks):
    """Compute union area inside the target by scanning horizontal bands."""
    x, y, w, h = target
    clipped = [(max(x,l), max(y,t), min(x+w,r), min(y+h,b)) for l,t,r,b in masks
               if l < x+w and r > x and t < y+h and b > y]
    if not clipped:
        return 0
    edges = sorted({v for _,t,_,b in clipped for v in (t,b)})
    area = 0
    for top, bottom in zip(edges, edges[1:]):
        end = x
        for left, right in sorted((l,r) for l,t,r,b in clipped if t <= top < b):
            area += max(0, right - max(left,end)) * (bottom-top)
            end = max(end, right)
    return area


def recount(profile):
    run = ROOT / "results" / profile
    meta = json.loads((run/"run.json").read_bytes())
    blob = (DATA/"test/annotations.json").read_bytes()
    require(sha256(blob).hexdigest() == meta["index_sha256"], "Annotation index changed")
    data = json.loads(blob)
    targets = defaultdict(list)
    for item in data["annotations"]:
        targets[item["image_id"]].append(item["bbox"])
    rows = (run/"masks.jsonl").read_bytes().splitlines()
    require(len(rows) == meta["frames"] == len(data["images"]) == 500, "Incomplete prediction run")
    positive = complete = untouched = clean_masked = covered = fields = 0
    for frame, line in zip(data["images"], rows):
        row = json.loads(line)
        require(row["id"] == frame["id"] and "boxes" in row, "Unexpected prediction row")
        for l,t,r,b in row["boxes"]:
            require(0 <= l < r <= frame["width"] and 0 <= t < b <= frame["height"], "Invalid mask")
        boxes = targets[row["id"]]
        if not boxes:
            clean_masked += bool(row["boxes"])
            continue
        positive += 1
        fields += len(boxes)
        areas = [coverage(rect, row["boxes"]) for rect in boxes]
        hits = sum(area == w*h for area, (_,_,w,h) in zip(areas, boxes))
        covered += hits
        complete += hits == len(boxes)
        untouched += 0 in areas
    summary = json.loads((run/"summary.json").read_bytes())
    for key, count, total in [
        ("full_zero_leak", complete, positive),
        ("screens_with_untouched", untouched, positive),
        ("oversmash_clean", clean_masked, len(rows)-positive),
        ("full_regions", covered, fields),
    ]:
        metric = summary[key]
        require((count,total) == (metric["count"],metric["total"]), f"{profile} mismatch in {key}")
    print(f"{profile:8}  {complete}/{positive} complete   {untouched} with an untouched field   "
          f"{clean_masked}/{len(rows)-positive} clean masked   {covered}/{fields} fields covered")


def main():
    for line in (ROOT/"results/fixtures.sha256").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        require(sha256((ROOT/name).read_bytes()).hexdigest() == digest, f"Changed fixture {name}")
    print("Recorded Windows predictions on synthetic screens")
    for profile in ("full", "compact"):
        recount(profile)
    print("\nLive text rules on a fictional note")
    text = (ROOT/"samples/traces/sample.txt").read_text(encoding="utf-8-sig")
    draft = CompactDetector().redact(text)
    require(all(x not in draft for x in ("428613","000412340009","ben.smith")) and
            "Please review" in draft, "Text regression")
    print(draft.strip())
    print("\nChecks passed. For the recorded visual demo, open release/Recall-call.html locally.")
    print("This check does not rerun OCR or neural inference. All drafts need review.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise SystemExit(f"Review failed. Check the extracted files. {exc}") from None
