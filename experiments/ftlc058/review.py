"""Reviewed SSA renumbering in FTLC 0.5.8, alongside the original manifests."""

import hashlib
import re

from modules import definition
from validate import require

RENUMBERED = {
    "R_RenderSegLoop": "59e13b386485d4ceb3141f8ee6b588816f8c0ba613a7785cbc9f362757c5dee4",
    "R_StoreWallRange": "aad6589e10976e39dd9ba6bbd4e8c65fd2515a9ee3f5942a5576fc983bfe4060",
}


def reviewed_digest(name, body, original):
    actual = hashlib.sha256(body.encode()).hexdigest()
    require(
        actual == original or actual == RENUMBERED.get(name),
        f"unreviewed module body for {name}",
    )
    return actual


def numbered(body):
    """Compare SSA def/use chains without relying on the exporter's ID allocation."""
    ids = {}
    return re.sub(r"%[0-9]+", lambda m: "%" + str(ids.setdefault(m[0], len(ids))), body)


def verify_renderer(old, new):
    # The next-ten harness isolates its functions in separate translation
    # units. The first ten also contain unused copies with different callees.
    units = {
        "r_draw": ("R_DrawSpanLow", "R_DrawColumnLow"),
        "r_plane": ("R_MapPlane",),
        "next/r_plane": ("R_DrawPlanes",),
        "r_things": ("R_DrawMaskedColumn",),
        "r_segs": ("R_RenderSegLoop",),
        "next/r_segs": ("R_StoreWallRange",),
    }
    for unit, names in units.items():
        prev, now = [(path / (unit + ".ir")).read_text() for path in (old, new)]
        for name in names:
            before, after = definition(prev, name), definition(now, name)
            if before != after:
                require(name in RENUMBERED, name)
                require(numbered(before) == numbered(after), name)
                reviewed_digest(
                    name, after, hashlib.sha256(before.encode()).hexdigest()
                )
