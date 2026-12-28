"""Late JT loop versioning for ordinary memory accesses in validated IR."""

import re

REG = r"[rg]\d+"


def quad(loop, free):
    # Four single-use LoadPair/StorePair operations. Both pointers must
    # advance by 32 on every backedge. If both are 16-byte aligned, they
    # cannot overlap by just eight bytes within either new operation.
    if len(loop) != 12:
        return
    load = re.fullmatch(rf"ldl \(({REG})\),r12", loop[0])
    store = re.fullmatch(rf"stl r12,\(({REG})\)", loop[1])
    if not load or not store:
        return
    src, dst = load[1], store[1]
    if src == dst or {src, dst} & {"r12", "r13"}:
        return
    for i in range(1, 4):
        if loop[2 * i : 2 * i + 2] != [
            f"ldl {8 * i}({src}),r12",
            f"stl r12,{8 * i}({dst})",
        ]:
            return
    if set(loop[8:10]) != {f"lda 32({p}),{p}" for p in (src, dst)}:
        return
    step = re.fullmatch(rf"addo ({REG}),({REG}),\2", loop[10])
    if (
        not step
        or {step[1], step[2]} & {src, dst, "r12", "r13"}
        or not loop[-1].startswith(f"cmpobne 0,{step[2]},")
    ):
        return
    for start in (4, 8):
        group = {f"r{i}" for i in range(start, start + 4)}
        if group.issubset(free) and group.isdisjoint((src, dst, step[1], step[2])):
            tmp = f"r{start}"
            guard = [
                f"or {src},{dst},{tmp}",
                f"and 15,{tmp},{tmp}",
                f"cmpobne 0,{tmp},",
            ]
            code = []
            for off in ("", "16"):
                code.extend([f"ldq {off}({src}),{tmp}", f"stq {tmp},{off}({dst})"])
            return guard, code + loop[8:]


def duplicate(loop, free):
    # Detect two parallel byte streams with the same even stride. Keep
    # both pointer updates so exit values and scalar tails are unchanged.
    if len(free) < 2 or len(loop) < 12:
        return
    bump = re.fullmatch(rf"lda (\d+)\(({REG})\),\2", loop[-4])
    if not bump or not int(bump[1]) or int(bump[1]) % 2:
        return
    stride, b = bump.groups()
    other = re.fullmatch(rf"lda {stride}\(({REG})\),\1", loop[-3])
    count = re.fullmatch(rf"subo 8,({REG}),\1", loop[-2])
    if not other or not count or not loop[-1].startswith(f"cmpoble 8,{count[1]},"):
        return
    a = other[1]
    if len({a, b, count[1]}) != 3:
        return
    tmp, scale = free[:2]
    if tmp == scale or {tmp, scale}.intersection(re.findall(REG, " ".join(loop))):
        return
    packed = []
    pairs = 0
    comparison = False
    byte = None
    body = iter(loop[:-4])
    for line in body:
        match = re.fullmatch(rf"stob ({REG}),(\d*)\(({REG})\)", line)
        if match:
            reg, off, p = match.groups()
            if reg != byte or int(off or 0) % 2 or p != a:
                return
            if next(body, None) != f"stob {reg},{off}({b})":
                return
            pairs += 1
            packed.extend([f"mulo {scale},{reg},{tmp}", f"stos {tmp},{off}({a})"])
            # Consume only exact consecutive stores of the same low byte.
            byte = None
        elif line.startswith("stob "):
            return
        else:
            op, _, args = line.partition(" ")
            if op not in (
                "ldob",
                "and",
                "or",
                "shri",
                "shro",
                "addo",
                "cmpi",
                "sell",
                "selge",
            ):
                return
            dest = args.rsplit(",", 1)[-1]
            if op in ("sell", "selge") and not comparison:
                return
            if op == "cmpi":
                comparison = True
            else:
                if dest in (a, b, count[1]):
                    return
                if op == "ldob":
                    byte = dest
                elif dest == byte:
                    byte = None
            packed.append(line)
    if pairs != 8:
        return
    return [
        f"bbs 0,{a},",
        f"addo 1,{a},{tmp}",
        f"cmpobne {tmp},{b},",
        f"ldconst 257,{scale}",
    ], packed + loop[-4:]


def version(lines, free):
    """Clone only straight-line loops with a single conditional backedge."""
    if len(free) < 2:
        return lines
    output = []
    i = 0
    while i < len(lines):
        label = lines[i]
        output.append(label)
        i += 1
        if not label.endswith(":") or "\n" in label:
            continue
        name = label[:-1]
        for j in range(i, min(i + 128, len(lines))):
            line = lines[j]
            if line.endswith(":"):
                break
            if not line.endswith("," + name):
                continue
            loop = lines[i : j + 1]
            result = quad(loop, free) or duplicate(loop, free)
            if result:
                guard, code = result
                fast, slow, done = (name + s for s in ("_packed", "_scalar", "_join"))
                output.extend(g + slow if g.endswith(",") else g for g in guard)
                output.extend(
                    [
                        fast + ":",
                        *code[:-1],
                        code[-1][: -len(name)] + fast,
                        "b " + done,
                        slow + ":",
                        *loop[:-1],
                        loop[-1][: -len(name)] + slow,
                        done + ":",
                    ]
                )
                i = j + 1
            break
    return output
