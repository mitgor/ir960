"""Exploratory policy. Choose the smaller measured instruction total per function."""

import json
import sys
from pathlib import Path

from prepare import names

out = Path(sys.argv[1])
data = json.loads((out / "top10.json").read_text())


def total(v, k):
    return sum(
        d["runs"][v]["functions"][k]["instructions"] for d in data["doom"].values()
    )


choices = {
    name: ("ir" if total("ir20", name) < total("gcc10", name) else "gcc")
    for name in names
}
(out / "mix.json").write_text(json.dumps(choices, indent=2) + "\n")
(out / "mix.objects").write_text("".join(f"{n}.{c}.obj\n" for n, c in choices.items()))
