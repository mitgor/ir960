"""Validate the small FTLC dialect before discarding operand widths."""

import re
from collections import Counter, defaultdict


def require(ok, what):
    if not ok:
        raise ValueError(f"unsupported IR or ABI: {what}")


def var(x):
    return x.startswith("%")


def parse(
    text,
    name,
    abi,
    internal,
    imports,
    alu,
    cmp,
    loads,
    stores,
    *,
    module=False,
    jt=False,
):
    ptr_return = abi.endswith("->p")
    if ptr_return:
        abi = abi[:-3]
    require(
        re.fullmatch(r"[a-zA-Z_]\w*", name) and re.fullmatch("[pi]{0,8}", abi), name
    )
    symbol = name if internal else "__ftl_export." + name
    matches = re.findall(
        r"^func " + re.escape(symbol) + r"\(([^)]*)\) -> (\w+) \{\n(.*?)^\}",
        text,
        re.MULTILINE | re.DOTALL,
    )
    require(len(matches) == 1, f"expected one definition of {symbol}")
    params, result, body = matches[0]
    require(
        (result == "i64" if ptr_return else result in ("i32", "void"))
        and params == ", ".join("i64" if t == "p" else "i32" for t in abi),
        f"{name} signature {abi}",
    )
    tails = set()
    blocks, ops, args, phi, edges, succ = {}, {}, {}, {}, defaultdict(list), {}
    locations = {}
    defined = set()
    b = None
    for line in body.splitlines():
        if m := re.fullmatch(r"(b\d+):(?:  ; preds(?: b\d+)*)?", line):
            b = m[1]
            require(b not in blocks, f"duplicate block {b}")
            blocks[b] = []
            continue
        ctx = f"{b}: {line.strip()}"
        m = re.fullmatch(
            r"  (?:(%\d+):(i32|i64) = )?([\w.]+)(?:!t\d+)?(?: (.*))?", line
        )
        require(b and m and b not in succ, ctx)
        d, ty, op, tail = m.groups()
        require(not d or d not in defined, ctx)
        if d:
            defined.add(d)
        if op == "Syscall.volatile_write1":
            # Byte-wide padding clears must never become wider RAM stores.
            require(
                ty == ("i32" if module else "i64")
                and tail
                and re.fullmatch(r"0, %\d+, 0", tail),
                ctx,
            )
            op, d, ty, tail = "Store.i8", None, None, tail[3:]
        if op in ("Syscall.volatile_read4", "Syscall.volatile_write4"):
            require(ty == "i64" and tail and tail.startswith("0, "), ctx)
            tail = tail[3:]
            if op.endswith("read4"):
                op = "Load.i32"
            else:
                op, d, ty = "Store.i32", None, None
        require(not op.startswith("Call."), ctx)
        require(not op.startswith("Tail."), ctx)
        if op == "MustTail":
            tails.add((b, len(blocks[b])))
            op = "Call"
        if op == "Call":
            target, _, tail = (tail or "").partition(" ")
            require(
                re.fullmatch(r"@[A-Za-z_][A-Za-z_0-9]*", target)
                and target[1:] in imports,
                ctx,
            )
            op = "Call." + target[1:]
        a = tail.split(", ") if tail else []
        if op == "Phi":
            require(d and a and all(x[1] == "Phi" for x in blocks[b]), ctx)
            phi[d] = []
            for entry in a:
                item = re.fullmatch(r"\[(b\d+): (%\d+|-?\d+)\]", entry)
                require(item, ctx)
                pred, val = item.groups()
                edges[pred, b].append((d, val))
                phi[d].append(val)
            a = []
        elif op == "Arg":
            require(
                b == next(iter(blocks)) and d and re.fullmatch(r"#[0-7]", tail or ""),
                ctx,
            )
            require(all(x[1] == "Arg" for x in blocks[b]), ctx)
            index = int(tail[1:])
            require(
                index < len(abi)
                and ty == ("i64" if abi[index] == "p" else "i32")
                and "g" + tail[1:] not in args.values(),
                ctx,
            )
            args[d] = "g" + tail[1:]
        else:
            arity = {
                "Br": 1,
                "CondBr": 3,
                "Ret": int(result != "void"),
                "Trunc": 1,
                "ZExt": 1,
                "SExt": 1,
                "Select": 3,
            }
            if module:
                arity.update(Address=0, Copy=1)
            if op in alu or op in cmp or op in stores:
                arity[op] = 2
            if op == "Store.i64":
                arity[op] = 2
            if op in loads or op == "Load.i64":
                arity[op] = 1
            ret = "i32"
            if op.startswith("Call."):
                sig = imports[op[5:]]
                if module:
                    sig, ret = sig
                    require(ty == ret, ctx)
                else:
                    require(re.fullmatch(r"[pi]{0,8}", sig) and ty == "i32", ctx)
                arity[op] = len(sig)
            require(arity.get(op) == len(a), ctx)
            require(
                bool(d)
                == (
                    op not in stores
                    and op not in ("Br", "CondBr", "Ret", "Store.i64")
                    and not (module and op.startswith("Call.") and ret is None)
                ),
                ctx,
            )
            if op in ("CondBr", "Br", "Ret"):
                succ[b] = a[1:] if op == "CondBr" else a if op == "Br" else []
                require(len(set(succ[b])) == len(succ[b]), ctx)
            if op in ("Shl", "Shr", "Sar"):
                # The JT packed-byte path also accepts (index & 3) << 3,
                # whose only possible shift distances are 0, 8, 16, 24.
                lane = False
                if jt and op == "Shr" and ty == "i32" and a[1] in ops:
                    kind, values, width = ops[a[1]]
                    if (
                        kind == "Shl"
                        and width == "i32"
                        and values[1] == "3"
                        and values[0] in ops
                    ):
                        mask, pair, width = ops[values[0]]
                        lane = mask == "And" and width == "i32" and pair[1] == "3"
                require(
                    lane
                    or (module and var(a[1]))
                    or (a[1].isdigit() and 0 <= int(a[1]) < 32),
                    ctx,
                )
            if op == "Load.i64":
                require(ty == "i64", ctx)
            if ty == "i64" and op == "Mul" and not jt:
                require(all(ops.get(v, ("",))[0] == "SExt" for v in a), ctx)
            if ty == "i64":
                require(
                    (jt and op in ("Sub", "Xor"))
                    or op
                    in (
                        "And",
                        "Or",
                        "Load.i64",
                        "Mul",
                        "Sar",
                        "Add",
                        "Shl",
                        "ZExt",
                        "SExt",
                        "Select",
                        "Load.i32",
                        "Load.si32",
                        "Load.i8",
                    ),
                    ctx,
                )
        if d:
            locations[d] = (b, len(blocks[b]))
            ops[d] = (op, a, ty)
        blocks[b].append((d, op, a))

    require(
        blocks and succ.keys() == blocks.keys(),
        f"missing terminator in {sorted(blocks.keys() - succ.keys())}",
    )
    pred = defaultdict(set)
    for b, targets in succ.items():
        for t in targets:
            require(t in blocks, f"{b} unknown successor {t}")
            pred[t].add(b)
    entry = next(iter(blocks))
    require(not pred[entry], "branch to entry")
    dom = {entry: {entry}}
    changed = True
    while changed:
        changed = False
        for b in blocks:
            parents = [dom[p] for p in pred[b] if p in dom]
            if parents:
                new = {b} | set.intersection(*parents)
                if new != dom.get(b):
                    dom[b] = new
                    changed = True
    require(dom.keys() == blocks.keys(), "unreachable block")

    def check(v, b, i, ctx):
        if not var(v):
            require(re.fullmatch(r"-?\d+", v) and -(1 << 31) <= int(v) < 1 << 32, ctx)
            return
        require(v in locations, ctx)
        source, n = locations[v]
        require(source in dom[b] and (source != b or n < i), ctx)

    def wide(v):
        return var(v) and ops[v][2] == "i64"

    # Pointers and low-word computations may wrap. A comparison observes
    # more than the low word, so establish the extension or a finite bound.
    signed = set()
    unsigned = set()
    for d, (op, a, ty) in ops.items():
        if ty != "i64":
            continue
        if op == "And" and a[1].isdigit() and int(a[1]) < 1 << 31:
            signed.add(d)
            unsigned.add(d)
        if op in ("SExt", "Load.si32"):
            signed.add(d)
        if op in ("ZExt", "Load.i32", "Load.i8", "Arg"):
            unsigned.add(d)
    bounded = set()
    for b, body in blocks.items():
        _, term, jump = body[-1]
        if term != "CondBr" or jump[1] != b:
            continue
        kind, pair, _ = ops.get(jump[0], ("", [], None))
        if kind != "Slt" or not pair[1].isdigit():
            continue
        inc = pair[0]
        op, a, ty = ops.get(inc, ("", [], None))
        if op != "Add" or ty != "i64" or not a[1].isdigit():
            continue
        start, step = a[0], int(a[1])
        if not (0 < step <= 32 and int(pair[1]) < 1 << 30 and start in phi):
            continue
        if (start, inc) not in edges[b, b]:
            continue
        seeds = [
            v
            for (p, t), pairs in edges.items()
            if t == b and p != b
            for x, v in pairs
            if x == start
        ]
        if seeds and all(v == "0" or v in bounded for v in seeds):
            bounded.update([start, inc])
    for b, body in blocks.items():
        for i, (d, op, a) in enumerate(body):
            ctx = f"{b}: {d or ''} {op} {', '.join(a)}"
            if op == "Arg":
                continue
            if op == "Phi":
                sources = [
                    (p, v)
                    for (p, t), pairs in edges.items()
                    if t == b
                    for x, v in pairs
                    if x == d
                ]
                require(
                    sources
                    and len(sources) == len(pred[b])
                    and {p for p, v in sources} == pred[b],
                    ctx,
                )
                for p, v in sources:
                    check(v, p, len(blocks[p]), ctx)
                    require(not var(v) or wide(v) == wide(d), ctx)
                continue
            values = a[:1] if op == "CondBr" else [] if op == "Br" else a
            for v in values:
                check(v, b, i, ctx)
            if op in cmp and any(map(wide, a)):
                require(all(not var(v) or wide(v) for v in a), ctx)

                def fits(v, op=op):
                    if v in bounded:
                        return True
                    if op.startswith("S"):
                        return v in signed or (not var(v) and int(v) < 1 << 31)
                    return v in unsigned or (not var(v) and int(v) >= 0)

                require(all(map(fits, a)), ctx + " unproved i64 comparison")
            elif op in alu:
                require(all(not var(v) or wide(v) == wide(d) for v in a), ctx)
            elif op in ("ZExt", "SExt", "Trunc"):
                require(
                    var(a[0]) and wide(d) == (op != "Trunc") and wide(a[0]) != wide(d),
                    ctx,
                )
            elif op == "Ret" and a:
                # A pointer result needs an explicit ABI and must return an
                # original pointer unchanged. Other i64 results stay forbidden.
                require(
                    a[0] in args and wide(a[0]) if ptr_return else not wide(a[0]), ctx
                )
            elif op.startswith("Call."):
                require(
                    all(
                        not var(v) or wide(v) == (t == "p")
                        for v, t in zip(
                            a, imports[op[5:]][0] if module else imports[op[5:]]
                        )
                    ),
                    ctx,
                )
            elif op == "Select":
                require(all(not var(v) or wide(v) == wide(d) for v in a[1:]), ctx)
            if op in ("CondBr", "Select"):
                require(var(a[0]) and ops[a[0]][0] in cmp, ctx)
            if op in loads or op in stores or op in ("Load.i64", "Store.i64"):
                require(wide(a[0]) != module, ctx)
    if tails:
        require(
            not any(
                op in RETURNS_TWICE for body in blocks.values() for _, op, _ in body
            ),
            "musttail in returns-twice function",
        )
        for b, i in tails:
            body = blocks[b]
            d, call, a = body[i]
            require(
                len(a) <= 8
                and not call.startswith("Call.ir_indirect")
                and body[i + 1 :] == [(None, "Ret", [d] if d else [])],
                "musttail requires a direct register call and immediate return",
            )
            body[i] = (d, "Tail." + call[5:], a)
    if jt:
        narrow_low_words(blocks, ops, phi)
    combine_wide(blocks, ops, phi)
    return blocks, ops, args, phi, edges, succ


RETURNS_TWICE = {
    "Call." + n for n in ("setjmp", "_setjmp", "sigsetjmp", "__sigsetjmp", "vfork")
}


def narrow_low_words(blocks, ops, phi):
    """Prove that a wide product or recurrence is observed only modulo 2**32.

    Follow both directions through arithmetic and phi cycles. An address,
    comparison, wide shift, or other consumer prevents narrowing. Arguments
    of type i64 are pointers here, so require explicit integer extensions.
    """
    allowed = {"Add", "Sub", "Mul", "And", "Or", "Xor", "Phi"}
    group = {d for d, (op, _, ty) in ops.items() if ty == "i64" and op in allowed}
    users = defaultdict(list)
    for body in blocks.values():
        for d, op, args in body:
            for v in phi[d] if op == "Phi" else args:
                if v in group:
                    users[v].append((d, op))
    seen = set()
    for root in group:
        if root in seen or ops[root][0] not in ("Mul", "Sub", "Xor"):
            continue
        pending, component, valid, trunc = [root], set(), True, False
        while pending:
            d = pending.pop()
            if d in component:
                continue
            component.add(d)
            op, args, _ = ops[d]
            for v in phi[d] if op == "Phi" else args:
                if v in group:
                    pending.append(v)
                elif var(v) and ops[v][0] not in ("SExt", "ZExt"):
                    valid = False
            for user, kind in users[d]:
                if user in group:
                    pending.append(user)
                elif kind == "Trunc":
                    trunc = True
                else:
                    valid = False
        seen.update(component)
        if valid and trunc:
            for d in component:
                op, args, _ = ops[d]
                ops[d] = (op, args, "i32")
        else:
            for d in component:
                op, args, _ = ops[d]
                require(
                    op not in ("Sub", "Xor")
                    and (
                        op != "Mul" or all(ops.get(v, ("",))[0] == "SExt" for v in args)
                    ),
                    "wide arithmetic escapes the low word",
                )


def combine_wide(blocks, ops, phi):
    """Preserve both words only in proved, single-use, adjacent operations.

    Never pass a true wide SSA definition on to the low-word allocator.
    Check operands and dominance on the original IR before combining.
    """
    uses = Counter(v for body in blocks.values() for _, _, a in body for v in a)
    uses.update(v for values in phi.values() for v in values)
    for b, body in blocks.items():
        out = []
        i = 0
        while i < len(body):
            d, op, a = body[i]
            ctx = f"{b}: {d} {op} requires a single-use wide pattern"
            if op == "Load.i64":
                require(uses[d] == 1 and i + 1 < len(body), ctx)
                # Address computation may sit between the two accesses.
                # Preserve the load position and forbid any intervening memory
                # operation or other use of the reserved register pair.
                j = i + 1
                while j < len(body) and body[j][1] == "Add":
                    j += 1
                require(j < len(body), ctx)
                _, store, pair = body[j]
                require(store == "Store.i64" and pair[1] == d, ctx)
                out.append((None, "LoadPair", a))
                out.extend(body[i + 1 : j])
                out.append((None, "StorePair", [pair[0]]))
                del ops[d]
                i = j + 1
            elif op == "Mul" and ops[d][2] == "i64":
                require(uses[d] == 1 and i + 2 < len(body), ctx)
                mid, shift, s = body[i + 1]
                dest, trunc, t = body[i + 2]
                require(
                    shift == "Sar"
                    and ops[mid][2] == "i64"
                    and s[0] == d
                    and 0 < int(s[1]) < 32
                    and uses[mid] == 1
                    and trunc == "Trunc"
                    and t == [mid],
                    ctx,
                )
                operands = [*a, s[1]]
                out.append((dest, "SMulShift", operands))
                ops[dest] = ("SMulShift", operands, "i32")
                del ops[d], ops[mid]
                i += 3
            else:
                require(
                    op != "Store.i64" and not (op == "Sar" and ops[d][2] == "i64"), ctx
                )
                out.append(body[i])
                i += 1
        blocks[b] = out
