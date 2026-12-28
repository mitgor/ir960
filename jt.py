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
            if kind.startswith("Call.") or kind in (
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

        def match(v, op, immediate=None):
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
        re.M,
    )

    def fill(m):
        load, value, store, _, base, add, x, y, dst = m.groups()
        if value in (x, y, dst) or base == dst:
            return m[0]
        return "\n".join((load, add, store))

    return pattern.sub(fill, asm)
