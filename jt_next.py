"""Opt-in late JT passes for the compiler's canonical assembly dialect.

Memory passes require ordinary RAM and an explicit alignment contract.
No implicit widening of volatile IR accesses. Labels are possible entries.
"""

import re

REG = r"[rg]\d+"
ALU = {
    "addo",
    "subo",
    "and",
    "andnot",
    "or",
    "xor",
    "shro",
    "shlo",
    "shri",
    "mulo",
    "mov",
    "ldconst",
    "lda",
}


def strength(lines):
    """Fold scaled induction addresses. Only overwrite a dead temporary."""
    out = []
    for line in lines:
        match = re.fullmatch(rf"addo ({REG}),({REG}),({REG})", line)
        if match and out:
            shift = re.fullmatch(
                rf"(shlo [0-4]|mulo (?:1|2|4|8|16)),({REG}),({REG})", out[-1]
            )
            a, b, d = match.groups()
            if shift and d == shift[3] and (a == d) != (b == d):
                op, value = shift[1].split()
                scale = 1 << int(value) if op == "shlo" else int(value)
                out[-1] = f"lda ({b if a == d else a})[{shift[2]}*{scale}],{d}"
                continue
        out.append(line)
    return out


def forward(lines):
    """Redundant full-word RAM transfers. Forget every fact on an aliasing
    store, join, branch, opaque opcode or clobber of the address/value."""
    facts = {}
    out = []
    for line in lines:
        op, _, args = line.partition(" ")
        if op not in ALU | {"ld", "st"}:
            facts.clear()
        elif op == "st":
            val, addr = args.split(",")
            if facts.get(addr) == val:
                continue
            facts = {addr: val}
        else:
            addr, d = args.rsplit(",", 1)
            src = facts.get(addr) if op == "ld" else None
            if src == d:
                continue
            if src:
                line = f"mov {src},{d}"
            facts = {
                a: r for a, r in facts.items() if d != r and d not in re.findall(REG, a)
            }
            if op == "ld" and d not in re.findall(REG, addr):
                facts[addr] = d
        out.append(line)
    return out


def factor(trips, body_words, overhead, *, lines=8, limit=16):
    """Largest exact divisor within a 16-byte-line loop budget."""
    if min(trips, body_words, lines, limit) < 1 or overhead < 0:
        raise ValueError("invalid loop")
    return next(
        (
            k
            for k in range(min(limit, trips), 1, -1)
            if trips % k == 0 and k * body_words + overhead <= 4 * lines
        ),
        1,
    )


def chains(order, profile):
    """Join hot edges by descending weight, keeping the entry first.
    jt.layout has already validated counts against the successors."""
    if not profile:
        return order
    paths = [[b] for b in order]
    edges = [
        (-count, a, b)
        for a, row in profile.items()
        for b, count in row.items()
        if len(row) == 2
        and count > max(v for t, v in row.items() if t != b)
        and b != order[0]
    ]
    for _, a, b in sorted(edges):
        first = next((p for p in paths if p[-1] == a), None)
        second = next((p for p in paths if p[0] == b), None)
        if first and second and first is not second:
            paths.remove(second)
            first.extend(second)
    return [b for path in paths for b in path]


def zeros(lines, scratch, name):
    """Version contiguous zero bytes in ordinary memory. Preserve tmp=0
    on both paths and leave the scalar stores available for misalignment."""
    out = []
    i = 0
    while i < len(lines):
        m = re.fullmatch(rf"mov 0,({REG})", lines[i])
        if m and i + 1 < len(lines):
            first = re.fullmatch(rf"stob {m[1]},\(({REG})\)", lines[i + 1])
            if first and len({m[1], first[1], scratch}) == 3:
                base = first[1]
                end = i + 2
                for off in range(1, 32):
                    if lines[end : end + 2] != [lines[i], f"stob {m[1]},{off}({base})"]:
                        break
                    end += 2
                n = (end - i) // 2 // 4 * 4
                if n >= 8:
                    slow = f"L{name}_jt_bytes_{i}"
                    out.extend(
                        [
                            lines[i],
                            f"and 3,{base},{scratch}",
                            f"cmpobne 0,{scratch},{slow}",
                        ]
                    )
                    out.extend(f"st {m[1]},{k}({base})" for k in range(0, n, 4))
                    out.extend(
                        [
                            "b " + slow + "_end",
                            slow + ":",
                            *lines[i + 1 : i + 2 * n : 2],
                            slow + "_end:",
                        ]
                    )
                    i += 2 * n
                    continue
        out.append(lines[i])
        i += 1
    return out


def unroll(lines, extra=()):
    """Unroll single-entry countdown loops. Body must neither inspect
    the counter nor branch. Keep the final subtraction for live-outs."""
    out = []
    refs = "\n".join([*lines, *extra])
    i = 0
    while i < len(lines):
        m = re.fullmatch(rf"(?:mov|ldconst) (0x[\da-f]+|\d+),({REG})", lines[i])
        if m and i + 1 < len(lines) and lines[i + 1].endswith(":"):
            label = lines[i + 1][:-1]
            count = int(m[1], 0)
            reg = m[2]
            j = i + 2
            while (
                j < len(lines)
                and lines[j].split(" ")[0]
                in ALU | {"ld", "st", "ldob", "ldos", "stos", "stob"}
                and reg not in re.findall(REG, lines[j])
            ):
                j += 1
            if (
                j > i + 2
                and count >= 2
                and lines[j : j + 2]
                == [f"subo 1,{reg},{reg}", f"cmpobne 0,{reg},{label}"]
                and len(re.findall(r"\b" + re.escape(label) + r"\b", refs)) == 2
            ):
                body = lines[i + 2 : j]
                # Conservative bound of two words per instruction.
                k = factor(count, 2 * len(body), 2, lines=8, limit=8)
                out.extend(
                    [
                        lines[i],
                        lines[i + 1],
                        *body * k,
                        f"subo {k},{reg},{reg}",
                        lines[j + 1],
                    ]
                )
                i = j + 2
                continue
        out.append(lines[i])
        i += 1
    return out
