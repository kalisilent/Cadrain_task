"""Recompute the complete metrics with the original raster scorer, without inference."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from score import score

data = ROOT/"data/screens-3000-500-500"
for profile in ("full","compact"):
    run = ROOT/"results"/profile
    rows, metrics = score(data/"test",run,data/"references")
    expected = json.loads((run/"summary.json").read_bytes())
    if metrics != expected:
        raise SystemExit(f"Mismatch for {profile}: {[k for k in expected if metrics.get(k)!=expected[k]]}")
    print(profile, len(rows), "screens. All summary fields reproduced.")
