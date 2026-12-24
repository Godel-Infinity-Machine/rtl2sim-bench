"""Render an offline trace inspector from the measured ablations and public pins."""
import json
from pathlib import Path
import tempfile

from . import ROOT, PUBLIC
from .demo import ORACLE, sha, variant
from probe import predict, read_cases, score


def render():
    data = json.loads((ROOT / "results" / "ablation.json").read_text())
    public = read_cases(PUBLIC)
    with tempfile.TemporaryDirectory() as temp:
        for row in data["candidates"]:
            name = row["candidate"]
            path = ORACLE
            if name != "oracle":
                path = Path(temp) / "candidate.py"
                path.write_bytes(variant([] if name == "starter" else name.split("+")).encode())
            if sha(path) != row["sha256"]:
                raise ValueError("Code changed. Check the experiments before rendering.")
            predictions = predict(path, public)
            if score(public, predictions, details=True) != row["public"]:
                raise ValueError(f"Report mismatch for {name}")
            row["predictions"] = predictions
    data["public"] = public
    raw = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    return template.replace("__DATA__", raw)


if __name__ == "__main__":
    output = ROOT / "docs" / "index.html"
    output.write_bytes(render().encode("utf-8"))
    print(output)
