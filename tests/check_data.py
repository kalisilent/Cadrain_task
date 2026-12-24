"""Validate the published split and, optionally, the original training ZIP without extracting it."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/screens-3000-500-500'
EXPECTED = {'train': (3000, 300, 27208), 'valid': (500, 50, 4360), 'test': (500, 50, 4175)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(split, read, labels, seen):
    data = json.loads(read('annotations.json'))
    cats = {c['id']: c['name'] for c in data['categories']}
    require(len(data['categories']) == len(cats) == len(labels) and
            [cats[k] for k in sorted(cats)] == labels, f'{split} label mismatch')
    files = {'annotations.json'}
    frames = {}
    for frame in data['images']:
        name = frame['file_name']
        require(name == Path(name).name and name.startswith(split + '-') and name.endswith('.png')
                and name not in files and frame['id'] not in frames, f'{split} invalid frame')
        files.add(name)
        blob = read(name)
        size = (frame['width'], frame['height'])
        require(blob[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', blob[16:24]) == size,
                f'{split} PNG size mismatch')
        digest = hashlib.sha256(blob).digest()
        require(digest not in seen, f'{split} repeated PNG')
        seen.add(digest)
        frames[frame['id']] = size
    ids = set()
    positive = set()
    for row in data['annotations']:
        key = row['image_id']
        require(key in frames and row['category_id'] in cats and row['id'] not in ids,
                f'{split} invalid annotation ID')
        ids.add(row['id'])
        positive.add(key)
        width, height = frames[key]
        x, y, w, h = row['bbox']
        require(0 <= x < x + w <= width and 0 <= y < y + h <= height, f'{split} bad box')
    counts = len(frames), len(frames) - len(positive), len(ids)
    require(counts == EXPECTED[split], f'{split} unexpected counts {counts}')
    print(split, counts[0], 'screens,', counts[1], 'clean,', counts[2], 'boxes')
    return {f'{split}/{name}' for name in files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Local training ZIP containing only train and valid')
    args = parser.parse_args()
    labels = json.loads((ROOT/'models/kaggle-nano-v3/nano/best.json').read_bytes())['labels']
    seen = set()
    check('test', lambda name: (DATA/'test'/name).read_bytes(), labels, seen)
    if args.archive:
        with zipfile.ZipFile(args.archive) as archive:
            expected = set()
            for split in ('train', 'valid'):
                expected.update(check(split, lambda name: archive.read(f'{split}/{name}'), labels, seen))
            paths = archive.namelist()
            require(len(paths) == len(expected) and set(paths) == expected, 'Unexpected archive members')
    print(len(seen), 'unique PNG files checked by SHA-256. Similar layouts can still recur.')


if __name__ == '__main__':
    main()
