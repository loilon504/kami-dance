"""LPIPS (AlexNet) of whole held-out sets against the drawings: to calibrate heldout_fix.py's numbers.

usage: python -I lpips_sets.py <drawings dir> <label=dir> ...
"""
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).parent))
import heldout_fix  # noqa: E402
import judge  # noqa: E402


def main() -> None:
    draw = Path(sys.argv[1])
    for item in sys.argv[2:]:
        label, d = item.split("=", 1)
        vals = []
        for path in sorted(Path(d).glob("f*.png")):
            truth, guess = judge.load(draw / path.name, 1), judge.load(path, 1)
            with torch.no_grad():
                vals.append(float(heldout_fix.NET(heldout_fix.tensor(truth), heldout_fix.tensor(guess))))
        print(json.dumps({"set": label, "n": len(vals), "lpips_mean": round(float(np.mean(vals)), 4)}))


if __name__ == "__main__":
    main()
