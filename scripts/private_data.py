"""قراءة ملفات المالك الخاصة: private/. ليست في هذا المستودع، ودليلها private/README.md."""
import gzip
import json
import re
from pathlib import Path

PRIVATE = Path(__file__).resolve().parent.parent / "private"
SOURCE = "external-db"   # وسم المصدر في الصفوف المأخوذة من قاعدة المالك
LIMIT = 50_000_000


def write(path, rows):
    """jsonl.gz ثابتة البصمة. وما جاوز 50 م.ب يُقسم أجزاءً."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n").encode() for r in rows]
    for old in path.parent.glob(path.name.replace(".jsonl.gz", "") + "*.jsonl.gz"):
        if re.fullmatch(re.escape(path.name[:-9]) + r"(-\d+)?\.jsonl\.gz", old.name):
            old.unlink()
    parts = 1
    while True:
        size = -(-len(data) // parts) or 1
        blobs = [gzip.compress(b"".join(data[i:i + size]), 9, mtime=0) for i in range(0, max(len(data), 1), size)]
        if max(map(len, blobs)) < LIMIT:
            break
        parts += 1
    for k, b in enumerate(blobs, 1):
        (path if parts == 1 else path.with_name(path.name.replace(".jsonl.gz", f"-{k}.jsonl.gz"))).write_bytes(b)
    return len(data)


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)
