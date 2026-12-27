"""Validate the small FTLC dialect before discarding operand widths."""

import re
from collections import defaultdict


def require(ok, what):
    if not ok:
        raise ValueError(f"unsupported IR or ABI: {what}")


def var(x):
    return x.startswith("%")


def parse(text, name, abi, internal, imports, alu, cmp, loads, stores):
    require(
        re.fullmatch(r"[a-zA-Z_]\w*", name) and re.fullmatch("[pi]{0,8}", abi), name
    )
    symbol = name if internal else "__ftl_export." + name
    matches = re.findall(
        r"^func " + re.escape(symbol) + r"\(([^)]*)\) -> (\w+) \{\n(.*?)^\}",
        text,
        re.M | re.S,
    )
    require(len(matches) == 1, f"expected one definition of {symbol}")
    params, result, body = matches[0]
    require(
        result in ("i32", "void")
        and params == ", ".join("i64" if t == "p" else "i32" for t in abi),
        f"{name} signature {abi}",
    )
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
        if op in ("Syscall.volatile_read4", "Syscall.volatile_write4"):
            require(ty == "i64" and tail and tail.startswith("0, "), ctx)
            tail = tail[3:]
            if op.endswith("read4"):
                op = "Load.i32"
            else:
                op, d, ty = "Store.i32", None, None
        require(not op.startswith("Call."), ctx)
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
                "Ret": int(result == "i32"),
                "Trunc": 1,
                "ZExt": 1,
                "SExt": 1,
                "Select": 3,
            }
            if op in alu or op in cmp or op in stores:
                arity[op] = 2
            if op in loads:
                arity[op] = 1
            if op.startswith("Call."):
                sig = imports[op[5:]]
                require(re.fullmatch(r"[pi]{0,8}", sig) and ty == "i32", ctx)
                arity[op] = len(sig)
            require(arity.get(op) == len(a), ctx)
            require(
                bool(d) == (op not in stores and op not in ("Br", "CondBr", "Ret")), ctx
            )
            if op in ("CondBr", "Br", "Ret"):
                succ[b] = a[1:] if op == "CondBr" else a if op == "Br" else []
                require(len(set(succ[b])) == len(succ[b]), ctx)
            if op in ("Shl", "Shr", "Sar"):
                require(a[1].isdigit() and 0 <= int(a[1]) < 32, ctx)
            if ty == "i64":
                require(
                    op
                    in (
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

                def fits(v):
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
                require(not wide(a[0]), ctx)
            elif op.startswith("Call."):
                require(
                    all(
                        not var(v) or wide(v) == (t == "p")
                        for v, t in zip(a, imports[op[5:]])
                    ),
                    ctx,
                )
            elif op == "Select":
                require(all(not var(v) or wide(v) == wide(d) for v in a[1:]), ctx)
            if op in ("CondBr", "Select"):
                require(var(a[0]) and ops[a[0]][0] in cmp, ctx)
            if op in loads or op in stores:
                require(wide(a[0]), ctx)
    return blocks, ops, args, phi, edges, succ
