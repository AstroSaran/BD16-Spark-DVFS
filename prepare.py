"""Check the source and select nested, deterministic edge samples."""
from pathlib import Path
from collections import Counter
import hashlib
import gzip
import json
import sys
import urllib.request

SOURCE = "https://snap.stanford.edu/data/web-Google.txt.gz"
SHA256 = "bcac0af0471d749f4a8c010bca92b61cf2868a0570741de06892fc062f265ea6"
DATA = Path("data")


def prepare(path):
    DATA.mkdir(exist_ok=True)
    if not path.exists():
        if path != DATA / "web-Google.txt.gz":
            raise FileNotFoundError(path)
        urllib.request.urlretrieve(SOURCE, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Unexpected input digest. Check the SNAP archive before proceeding.")
    samples = {s: Counter() for s in [50, 10]}
    count = 0
    with gzip.open(path, "rt", encoding="ascii") as stream, \
            (DATA / "50.tsv").open("w", newline="") as small, \
            (DATA / "10.tsv").open("w", newline="") as large:
        for line in stream:
            if line.startswith("#") or not line.strip():
                continue
            a, b = map(int, line.split())
            if min(a, b) < 0:
                raise ValueError("Negative vertex ID")
            for stride, output in ((50, small), (10, large)):
                if count % stride == 0:
                    output.write(f"{a}\t{b}\n")
                    samples[stride].update((a, b))
            count += 1
    assert count == 5105039
    summary = dict(url=SOURCE, sha256=SHA256, valid_edges=count, samples={})
    for stride, c in samples.items():
        summary["samples"][stride] = dict(edges=sum(c.values()) // 2, nodes=len(c),
                                          max_degree=max(c.values()), size_bytes=(DATA / f"{stride}.tsv").stat().st_size)
    Path("results").mkdir(exist_ok=True)
    Path("results/dataset.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA / "web-Google.txt.gz")
