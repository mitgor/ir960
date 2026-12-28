"""Reviewed IR960 specializations for the fixed-tree gzip benchmark."""

import re
import hashlib
from collections import Counter
from ports.rtems.ten.loops import change
from pathlib import Path
import sys
from modules import definition

WRAPPERS = {
    "gz_encode": "07f02b07693d4d061873a2ee16d2f42403c46867679a9f0fb65e8b23bc83c2ca",
    "gz_decode": "f24a207a75d210392d9470adc125af4949093bd922f60b2037a5e32ce01bedea",
}


def wrappers(out):
    source = Path(__file__).with_name("codec.c").read_text()
    decls = re.sub(
        r"^unsigned (gz_\w+)\([^\n]*\)\n\{.*?^\}",
        lambda m: m[0] if m[1] in WRAPPERS else m[0].splitlines()[0] + ";",
        source,
        flags=re.M | re.S,
    )
    (out / "wrappers.c").write_text(decls)


def tables():
    """Pack bit length in the upper bits, payload in the low nine."""
    encode = []
    decode = [0] * 512
    for s in range(288):
        if s < 144:
            code, width = s + 48, 8
        elif s < 256:
            code, width = s + 256, 9
        elif s < 280:
            code, width = s - 256, 7
        else:
            code, width = s - 88, 8
        rev = int(f"{code:0{width}b}"[::-1], 2)
        encode.append(width << 9 | rev)
        for i in range(rev, 512, 1 << width):
            if decode[i]:
                raise ValueError("ambiguous prefix")
            decode[i] = width << 9 | s
    if not all(decode):
        raise ValueError("incomplete tree")
    return encode, decode


# The final mask may be scheduled after other loads in the hash loop.
BYTE = re.compile(
    r"  (%\d+):i32 = Shr (%\d+), 2\n"
    r"  (%\d+):i64 = ZExt \1\n"
    r"  (%\d+):i64 = Shl \3, 2\n"
    r"  (%\d+):i64 = Add (%\d+), \4\n"
    r"  (%\d+):i32 = Load.i32!t2 \5\n"
    r"  (%\d+):i32 = And \2, 3\n"
    r"  (%\d+):i32 = Shl \8, 3\n"
    r"  (%\d+):i32 = Shr \7, \9\n"
)


def bytes_at(body):
    counts = Counter(re.findall(r"%\d+", body))
    for match in list(BYTE.finditer(body)):
        word, i, ext, scale, addr, base, load, lane, shift, value = match.groups()
        if any(
            counts[x] != 2 for x in (word, ext, scale, addr, load, lane, shift, value)
        ):
            continue
        mask = re.search(rf"  (%\d+):i32 = And {value}, 255\n", body)
        if mask:
            body = body.replace(mask[0], "").replace(
                match[0],
                f"  {ext}:i64 = ZExt {i}\n  {addr}:i64 = Add {base}, {ext}\n  {mask[1]}:i32 = Load.i8 {addr}\n",
            )
    return body


def put_byte(i, value, word, byte, join):
    # First write to each output word also clears unwritten high lanes.
    # This preserves padding even when the caller supplied dirty buffers.
    lane, first, index, addr = range(700 + word * 4, 704 + word * 4)
    return f"""  %{lane}:i32 = And %{i}, 3
  %{first}:i32 = Eq %{lane}, 0
  %{index}:i64 = ZExt %{i}
  %{addr}:i64 = Add %2, %{index}
  CondBr %{first}, b{word}, b{byte}
b{word}:
  Store.i32 %{addr}, %{value}
  Br b{join}
b{byte}:
  Store.i8 %{addr}, %{value}
  Br b{join}
"""


def specialize(out, bodies):
    # Compile just the two entry points with external helper declarations.
    text = (out / "wrappers.ir").read_text()
    for k, sha in WRAPPERS.items():
        v = definition(text, k)
        if hashlib.sha256(v.encode()).hexdigest() != sha:
            raise ValueError(f"unreviewed gzip wrapper {k}")
        bodies[k] = v
    for k in bodies:
        bodies[k] = bytes_at(bodies[k])

    # Out-of-tree arguments to the exported helper retain the C fallback.
    v = bodies["gz_symbol"]
    bodies["gz_symbol"] = (
        v[: v.index("  %11:i32")]
        + """  %6:i32 = Ult %5, 288
  CondBr %6, b1, b2
b1:
  %7:i64 = GlobalAddr gz_encode_table
  %8:i64 = ZExt %5
  %9:i64 = Shl %8, 1
  %10:i64 = Add %7, %9
  %11:i32 = Load.i16 %10
  %12:i32 = And %11, 511
  %13:i32 = Shr %11, 9
  %14:i32 = Call @gz_put %3, %4, %12, %13
  Ret %14
b2:
  %15:i32 = Add %5, -88
  %16:i32 = Call @gz_rev %15, 8
  %17:i32 = Call @gz_put %3, %4, %16, 8
  Ret %17
}"""
    )
    v = change(
        bodies["gz_unpack"],
        "  %201:i32 = And %198, 341",
        "  %53:i32 = Eq %160, 256",
        """  %710:i64 = GlobalAddr gz_decode_table
  %711:i64 = ZExt %200
  %712:i64 = Shl %711, 1
  %713:i64 = Add %710, %712
  %714:i32 = Load.i16 %713
  %715:i32 = Shr %714, 9
  %152:i32 = Add %150, %715
  %160:i32 = And %714, 511
""",
    )
    v = change(
        v, "  %78:i32 = Shl %158, 3", "\nb15:", put_byte(158, 160, 12, 13, 15).rstrip()
    )
    v = v.replace("  %135:i32 = Shl %156, 3\n", "")
    bodies["gz_unpack"] = change(
        v, "  %442:i32 = Shr %135, 5", "\nb39:", put_byte(156, 440, 36, 37, 39).rstrip()
    )

    data = [".align 2"]
    for name, entries in zip(("encode", "decode"), tables()):
        data.append(f"_gz_{name}_table:")
        for i in range(0, len(entries), 16):
            data.append(".short " + ",".join(map(str, entries[i : i + 16])))
    return data


if __name__ == "__main__":
    wrappers(Path(sys.argv[1]))
