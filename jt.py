"""Opt-in 80960JT policies for validated IR. See docs/i960/optimization.md."""

from collections import defaultdict

from validate import require

INVERSE = {"e": "ne", "ne": "e", "l": "ge", "le": "g", "g": "le", "ge": "l"}


def streams(blocks, ops, args, phi, edges, succ, addr, memory):
    """Replace repeated base[index + offset] addresses with loop pointers.

    Use a fresh phi per invariant argument and stride. All entries must
    start at zero and the only backedge must be a constant self-increment.
    Preserve the original index for comparisons, exits and scalar tails.
    """
    sites = defaultdict(set)
    for b, body in blocks.items():
        for _, op, a in body:
            if op in memory:
                sites[a[0]].add(b)
    for b, body in blocks.items():
        if b not in succ[b]:
            continue
        preds = [p for p in blocks if b in succ[p] and p != b]
        if not preds:
            continue
        groups = defaultdict(list)
        for _, op, a in body:
            if op not in memory or sites[a[0]] != {b}:
                continue
            parts, scale, off = addr[a[0]]
            if len(parts) == 2 and parts[0] in args and 0 <= off <= 4095:
                groups[(*parts, scale)].append(a[0])
        # Multiple streams sharing an index already have a single update.
        # Keeping MEMB scaled indexing avoids one cursor add per stream.
        shared = defaultdict(set)
        for base, index, scale in groups:
            shared[index].add((base, scale))
        back = dict(edges[b, b])
        for (base, index, scale), refs in groups.items():
            if len(shared[index]) > 1:
                continue
            if len(refs) < 2 or index not in back or back[index] not in ops:
                continue
            op, operands, _ = ops[back[index]]
            if op != "Add" or operands[0] != index or not operands[1].isdigit():
                continue
            stride = scale * int(operands[1])
            if not 0 < stride <= 4095 or any(
                dict(edges[p, b]).get(index) != "0" for p in preds
            ):
                continue
            indexed, advancing = stream_cost([addr[ref][2] for ref in refs], stride)
            if advancing >= indexed:
                continue
            ptr = f"%jt{len(ops)}"
            advance = ptr + "next"
            phi[ptr] = [base] * len(preds) + [advance]
            for p in preds:
                edges[p, b].append((ptr, base))
            edges[b, b].append((ptr, advance))
            ops[ptr] = ("Phi", [], "i64")
            ops[advance] = ("Add", [ptr, str(stride)], "i64")
            body.insert(0, (ptr, *ops[ptr][:2]))
            body.insert(-1, (advance, *ops[advance][:2]))
            for ref in refs:
                addr[ref] = ([ptr], 1, addr[ref][2])


def schedule(body, inputs, loads):
    """Fill an immediate use gap without moving memory, calls or branches.

    Only hoist pure word operations. Check every crossed definition,
    including addresses hidden behind folded loads and stores.
    """
    simple = {"Add", "Sub", "And", "Or", "Xor", "Shl", "Shr", "Sar"}
    for i in range(len(body) - 2):
        result, op, _ = body[i]
        if op not in loads and op != "Mul":
            continue
        _, consumer, a = body[i + 1]
        if result not in inputs(consumer, a):
            continue
        defined = {result}
        # Moving an induction update above a remaining use of its old
        # value prevents coalescing the loop phi with its backedge.
        crossed = set()
        for j in range(i + 1, min(i + 6, len(body))):
            d, kind, values = body[j]
            if kind.startswith(("Call.", "Tail.")) or kind in (
                "Phi",
                "Arg",
                "Br",
                "CondBr",
                "Ret",
            ):
                break
            if kind in simple and not (defined | crossed).intersection(values):
                body.insert(i + 1, body.pop(j))
                break
            defined.add(d)
            crossed.update(v for v in inputs(kind, values) if v.startswith("%"))
    return body


def layout(order, succ, profile):
    """Move a measured hot successor beside its source when still unplaced."""
    if profile is None:
        return order
    require(isinstance(profile, dict), "invalid JT profile")
    for block, counts in profile.items():
        require(
            block in succ
            and len(succ[block]) == 2
            and isinstance(counts, dict)
            and set(counts) == set(succ[block])
            and all(type(n) is int and n >= 0 for n in counts.values()),
            f"invalid JT profile edge {block}",
        )
    order = list(order)
    for i, b in enumerate(order):
        if b not in profile:
            continue
        t, f = succ[b]
        counts = profile[b]
        if counts[t] == counts[f]:
            continue
        hot = max(counts, key=counts.get)
        if order.index(hot) > i + 1:
            order.remove(hot)
            order.insert(i + 1, hot)
    return order


def narrow_bytes(blocks, ops, uses, skip):
    """Recognize little-endian packed byte reads, preserving the load site.

    Only match ordinary i32 word loads. Volatile_read4 carries i64 even
    after the validator normalizes its mnemonic. Each removed intermediate
    must have just one consumer, in this same basic block.
    """
    for body in blocks.values():
        positions = {d: i for i, (d, _, _) in enumerate(body) if d}
        removed = set()

        def match(v, op, immediate=None, positions=positions):
            if v not in positions or v in skip or uses[v] != 1:
                return None
            kind, a, _ = ops[v]
            if kind != op or (immediate is not None and a[1] != immediate):
                return None
            return a

        for d, kind, a in body:
            if kind != "And" or a[1] != "255" or d in skip:
                continue
            shifted = match(a[0], "Shr")
            if not shifted:
                continue
            word, amount = shifted
            load = match(word, "Load.i32")
            lane = match(amount, "Shl", "3")
            if not load or ops[word][2] != "i32" or not lane:
                continue
            address = match(load[0], "Add")
            index = match(lane[0], "And", "3")
            if (
                not address
                or not address[0].startswith("%")
                or not index
                or not index[0].startswith("%")
            ):
                continue
            scale = match(address[1], "Shl", "2")
            if not scale or match(scale[0], "Shr", "2") != [index[0], "2"]:
                continue
            # The address is unshared, so the byte index can replace the
            # rounded offset. Give the load the final mask's SSA name.
            ptr = load[0]
            args = [address[0], index[0]]
            ops[ptr] = ("Add", args, ops[ptr][2])
            body[positions[ptr]] = (ptr, "Add", args)
            ops[d] = ("Load.i8", [ptr], "i32")
            body[positions[word]] = (d, "Load.i8", [ptr])
            skip.update((scale[0], address[1], word, lane[0], amount, a[0]))
            removed.add(positions[d])
        if removed:
            body[:] = [ins for i, ins in enumerate(body) if i not in removed]


def share_tests(lines):
    """Reuse an unchanged comparison for adjacent selects in one block."""
    result = []
    for line in lines:
        if (
            line.startswith(("cmpo ", "cmpi "))
            and len(result) >= 2
            and result[-2] == line
        ):
            prior = result[-1]
            operands = line.split()[1].split(",")
            if prior.startswith("sel") and prior.rsplit(",", 1)[1] not in operands:
                continue
        result.append(line)
    return result


def schedule_transfers(asm):
    """Fill a late scalar load/store dependency with independent unsigned add.

    Match only straight-line triples in generated assembly. Reject any
    read of the loaded register and any change to the store operands.
    Memory order, widths, labels and instruction sizes stay fixed.
    """
    import re

    reg = r"[gr]\d+"
    pattern = re.compile(
        rf"^(ld(?:ob|os)? [^\n,]+,({reg}))\n"
        rf"(st(?:ob|os)? \2,(-?\d*\(({reg})\)))\n"
        rf"(addo (\d+|{reg}),({reg}),({reg}))$",
        re.MULTILINE,
    )

    def fill(m):
        load, value, store, _, base, add, x, y, dst = m.groups()
        if value in (x, y, dst) or base == dst:
            return m[0]
        return f"{load}\n{add}\n{store}"

    return pattern.sub(fill, asm)


# Relative execution costs from the Jx manual, Appendix B. These are
# instruction-selection weights, not a simulator of the memory system.
WEIGHTS = {
    "mov": 1,
    "movl": 4,
    "movt": 5,
    "modify": 6,
    "and": 1,
    "or": 1,
    "cmp": 1,
    "sel": 1,
    "test": 4,
    "cmpb": 1,
    "taken": 1,
    "indirect": 1,
    "indexed": 6,
    "displaced": 2,
    "extension": 1,
    "update": 1,
}


def issue(*ops):
    return sum(WEIGHTS[op] for op in ops)


def saves(moves, grouped):
    """Compare legal packed saves against individual independent moves."""
    scalar = [f"mov {src},{dst}" for src, dst in moves]
    packed = grouped(moves)
    return min(
        (scalar, packed),
        key=lambda code: (issue(*(x.split()[0] for x in code)), len(code)),
    )


def prefer_select():
    # A branch diamond for two available values needs a comparison, a
    # move and at least one taken branch on the ordinary two-arm path.
    return issue("cmp", "sel") <= issue("cmpb", "mov", "taken")


def stream_cost(offsets, stride):
    """JT issue-cost proxy for MEMB versus short displacements plus one add.

    Count an extra unit for the extension word of a displaced MEMB.
    Preserve the simpler form on ties. No cache or dynamic stall prediction.
    """
    indexed = sum(
        issue("indexed") if off == 0 else issue("displaced", "extension")
        for off in offsets
    )
    advancing = (
        len(offsets) * issue("indirect")
        + issue("update")
        + (issue("extension") if stride > 31 else 0)
    )
    return indexed, advancing


def fill_threshold():
    """Choose a profitable multiple of the eight-byte input loop.

    Each original group needs eight stores, two updates and one branch.
    Charge the wide path for its guards, broadcast, possible alignment
    peel, exit and instruction footprint. Require a full 32-byte group.
    """
    setup = 8 + 3 * 5 + 2 + 4
    bulk = 8 * issue("indirect") + 2 * issue("update", "extension") + issue("cmpb")
    return (
        32
        if setup + bulk
        < 4 * (8 * issue("indirect") + 2 * issue("update") + issue("cmpb"))
        else None
    )


def costed_loops(lines, free):
    """Apply late, register-checked decisions to scalar JT code only."""
    import re

    # Redundant rematerialization of store constants is common after
    # lowering unrolled fills. Never cross labels, memory reads or calls.
    result = []
    known = None
    for line in lines:
        if line.startswith("mov 0,"):
            if known == line:
                continue
            known = line
        elif not line.startswith(("st ", "stob ", "stos ")):
            known = None
        result.append(line)
    threshold = fill_threshold()
    if len(free) < 2 or threshold is None:
        return result
    tmp = free[0]
    # The emitter represents volatile word stores as st, never as stob.
    # Require all eight addresses in order and an unsigned count backedge.
    # Scratch is supplied by the allocator after final constant placement.
    reg = r"[gr]\d+"
    output = []
    for i, line in enumerate(result):
        output.append(line)
        if not line.endswith(":") or i + 11 >= len(result):
            continue
        first = re.fullmatch(rf"stob ({reg}),\(({reg})\)", result[i + 1])
        sub = re.fullmatch(rf"subo 8,({reg}),\1", result[i + 10])
        if not first or not sub:
            continue
        val, ptr = first.groups()
        count = sub[1]
        if len({val, ptr, count, tmp, free[1]}) != 5:
            continue
        name = line[:-1]
        expected = [f"stob {val},{j}({ptr})" for j in range(1, 8)]
        expected += [f"addo 8,{ptr},{ptr}", sub[0], f"cmpoble 8,{count},{name}"]
        if result[i + 2 : i + 12] != expected:
            continue
        # The old backedge bypasses dispatch. Peel at most three bytes,
        # then broadcast the low byte. Leave <8 bytes to the old tail.
        slow = name + "_bytes"
        done = name + "_wide_done"
        bulk = name + "_wide"
        align = name + "_align"
        output.extend(
            [
                f"cmpobge {threshold - 1},{count},{slow}",
                align + ":",
                f"and 3,{ptr},{tmp}",
                f"cmpobe 0,{tmp},{bulk}_setup",
                f"stob {val},({ptr})",
                f"addo 1,{ptr},{ptr}",
                f"subo 1,{count},{count}",
                f"cmpobl 31,{count},{align}",
                f"b {slow}",
                bulk + "_setup:",
                f"shlo 24,{val},{tmp}",
                f"shro 24,{tmp},{tmp}",
                f"ldconst 0x1010101,{free[1]}",
                f"mulo {free[1]},{tmp},{tmp}",
                bulk + ":",
                *(f"st {tmp},{off}({ptr})" for off in range(0, 32, 4)),
                f"lda 32({ptr}),{ptr}",
                f"lda -32({count}),{count}",
                f"cmpobl 31,{count},{bulk}",
                f"cmpobg 8,{count},{done}",
                slow + ":",
            ]
        )
        result[i + 11] = f"cmpoble 8,{count},{slow}\n{done}:"
    return output
