"""Experimental scalar i960 backend for FTLC 0.5.5 --emit-ir reactor exports.

The caller supplies a word/pointer ABI. FTLC represents wasm32 addresses as
i64 inside the optimizer. Only low-word address arithmetic is supported.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import jt as jt_policy
from spill import emit_stack
from validate import parse, require, var

ALU = {
    "Add": "addo",
    "Sub": "subo",
    "Mul": "mulo",
    "Xor": "xor",
    "And": "and",
    "Or": "or",
    "Shl": "shlo",
    "Shr": "shro",
    "Sar": "shri",
}
CMP = {
    "Eq": "e",
    "Ne": "ne",
    "Uge": "ge",
    "Ugt": "g",
    "Ult": "l",
    "Ule": "le",
    "Sge": "ge",
    "Sgt": "g",
    "Slt": "l",
    "Sle": "le",
}
SWAP = {"e": "e", "ne": "ne", "ge": "le", "le": "ge", "g": "l", "l": "g"}
LOAD = {"Load.i8": "ldob", "Load.si8": "ldib", "Load.i32": "ld", "Load.si32": "ld"}
STORE = {"Store.i8": "stob", "Store.i32": "st"}


def schedule_index_updates(body):
    """Fill a load-use gap with independent arithmetic, keeping all memory in order."""
    body = list(body)
    for i in range(len(body) - 3):
        (first, op, _), (second, op2, _), (_, op3, _), update = body[i : i + 4]
        if (
            op == "Load.i8"
            and op2 == "Load.i8"
            and op3 == "Store.i8"
            and update[1] == "Add"
            and not {first, second}.intersection(update[2])
        ):
            body.insert(i + 1, body.pop(i + 3))
    return body


def compile_one(
    text,
    name,
    abi,
    internal=False,
    imports=None,
    schedule=False,
    *,
    jt=False,
    profile=None,
    jt_next=False,
):
    jt = jt or jt_next
    require(jt or profile is None, "profiles require --jt")

    def validated():
        return parse(
            text, name, abi, internal, imports or {}, ALU, CMP, LOAD, STORE, jt=jt
        )

    # Reparse between attempts because allocation mutates the SSA graph.
    # An additional pointer or a rescheduled operation can extend live ranges.
    if jt:
        try:
            return emit_registers(
                name,
                validated(),
                schedule,
                jt=True,
                profile=profile,
                advanced=jt_next,
                ordinary="Syscall.volatile_" not in text,
                volatile_bytes="Syscall.volatile_write1 " in text,
            )
        except Pressure:
            pass
    try:
        return emit_registers(name, validated(), schedule)
    except Pressure:
        parsed = validated()
        require(
            not any(
                op in ("SMulShift", "LoadPair")
                for body in parsed[0].values()
                for _, op, _ in body
            ),
            "wide operations cannot spill",
        )
    return emit_stack(name, parsed, ALU, CMP, LOAD, STORE)


class Pressure(Exception):
    pass


def emit_registers(
    name,
    parsed,
    schedule,
    module=None,
    *,
    jt=False,
    profile=None,
    advanced=False,
    ordinary=False,
    volatile_bytes=False,
):
    alu, loads, stores = ALU, LOAD, STORE
    if module:
        alu, loads, stores = module.tables
    blocks, ops, args, phi, edges, succ = parsed
    # On a word-only ABI, extension/truncation pairs are register aliases.
    alias = {
        d: a[0]
        for d, (op, a, _) in ops.items()
        if op in ("ZExt", "SExt", "Trunc", "Copy") and var(a[0])
    }

    tune = module is not None and module.tune
    compact = tune and module.compact
    extended = compact and module.extended
    if tune:
        alias.update(module.repeated_loads(blocks, succ))

    def canonical(v):
        while v in alias:
            v = alias[v]
        return v

    for b, body in blocks.items():
        blocks[b] = [
            (d, op, list(map(canonical, a))) for d, op, a in body if d not in alias
        ]
    for d, (op, a, ty) in ops.items():
        ops[d] = op, list(map(canonical, a)), ty
    for pairs in edges.values():
        pairs[:] = [(d, canonical(v)) for d, v in pairs]
    for d, values in phi.items():
        phi[d] = list(map(canonical, values))
    uses = Counter(v for body in blocks.values() for _, _, a in body for v in a)
    uses.update(v for values in phi.values() for v in values)

    # Rebuild base + scaled index + displacement in the MEM instruction.
    # Only remove address nodes when all uses have been folded.
    skip, addr, cond = set(alias), {}, {}
    guarded = {}
    bits = {}
    if module:
        skip.update(module.addresses)
    if jt:
        jt_policy.narrow_bytes(blocks, ops, uses, skip)
    if compact and (
        not jt or jt_policy.issue("modify") <= jt_policy.issue("and", "and", "or")
    ):
        module.combine_masks(blocks, ops, uses, skip)

    def address(p):
        displacement, scale = 0, 1
        op, a, _ = ops[p]
        if (
            op == "Add"
            and var(a[0])
            and not var(a[1])
            and (-4095 if extended else 0) <= int(a[1]) <= 4095
        ):
            displacement = int(a[1])
            p = a[0]
            op, a, _ = ops[p]
        parts = [p]
        if op == "Add" and all(map(var, a)):
            base, index = a
            if tune:
                # The displacement may have been added to the base before
                # adding the index. MEMB can encode all three components.
                kind, inner, _ = ops[base]
                if (
                    kind == "Add"
                    and var(inner[0])
                    and inner[1].isdigit()
                    and displacement + int(inner[1]) <= 4095
                ):
                    base = inner[0]
                    displacement += int(inner[1])
            mode, shift, _ = ops[index]
            if mode == "Shl" and shift[1] in ("1", "2", "3") and var(shift[0]):
                index, scale = shift[0], 1 << int(shift[1])
            parts = [base, index]
        return parts, scale, displacement

    for body in blocks.values():
        for d, op, a in body:
            if op in loads or op in stores or op in ("LoadPair", "StorePair"):
                require(var(a[0]), a)
                addr[a[0]] = address(a[0])
            if op in ("CondBr", "Select"):
                test = a[0]
                mode, pair, _ = ops[test]
                require(mode in CMP and uses[test] == 1, test)
                cond[test] = pair
                if (
                    op == "CondBr"
                    and mode in ("Eq", "Ne")
                    and var(pair[0])
                    and pair[1] == "0"
                    and uses[pair[0]] == 1
                ):
                    mask_op, operands, _ = ops[pair[0]]
                    if mask_op == "And" and not var(operands[1]):
                        mask = int(operands[1]) & 0xFFFFFFFF
                        if mask and not mask & (mask - 1) and var(operands[0]):
                            skip.add(pair[0])
                            bits[test] = mask.bit_length() - 1
                            cond[test] = operands[:1]
                            # Test the already shifted value if available. This
                            # lets the loop reuse the input register in place.
                            for value, kind, params in body:
                                if (
                                    kind == "Shr"
                                    and params[0] == operands[0]
                                    and not var(params[1])
                                ):
                                    shift = int(params[1])
                                    if 0 < shift <= bits[test]:
                                        bits[test] -= shift
                                        cond[test] = [value]
                                        break
                if tune and not jt and op == "Select" and var(a[1]) and uses[a[1]] == 1:
                    # Sink a pure, single-use true arm into the branch. Its
                    # inputs must remain live up to the select itself.
                    kind, operands, _ = ops[a[1]]
                    if kind in ("Add", "Sub") or (compact and kind == "Or"):
                        guarded[test] = kind, operands
                        skip.add(a[1])
                skip.add(test)

    order = module.layout(blocks, succ) if tune else list(blocks)
    if jt:
        order = jt_policy.layout(order, succ, profile)
        if advanced:
            import jt_next

            order = jt_next.chains(order, profile)
        jt_policy.streams(
            blocks,
            ops,
            args,
            phi,
            edges,
            succ,
            addr,
            set(loads) | set(stores) | {"LoadPair", "StorePair"},
        )

    def inputs(op, a):
        if op in loads or op in stores or op in ("LoadPair", "StorePair"):
            return addr[a[0]][0] + a[1:]
        if op == "Select":
            if a[0] in guarded:
                return cond[a[0]] + guarded[a[0]][1] + a[2:]
            return cond[a[0]] + a[1:]
        return cond[a[0]] if op == "CondBr" else a

    while True:
        used = {
            v
            for body in blocks.values()
            for d, op, a in body
            if d not in skip
            for v in inputs(op, a)
        }
        used.update(v for values in phi.values() for v in values)
        dead = {
            d for d, (op, _, _) in ops.items() if op in ("Add", "Shl") and d not in used
        }
        if dead <= skip:
            break
        skip.update(dead)

    if jt:
        for b, body in blocks.items():
            blocks[b] = jt_policy.schedule(
                [ins for ins in body if ins[0] not in skip], inputs, loads
            )
    elif schedule:
        for b, body in blocks.items():
            blocks[b] = schedule_index_updates(
                [ins for ins in body if ins[0] not in skip]
            )

    # Phi uses are live on their incoming edge, never on every predecessor.
    live = {b: set() for b in blocks}
    graph = defaultdict(set)
    # A call changes the global argument registers and opens a new local
    # register frame. Locals in this frame survive the return.
    across = set()
    nonleaf = any(
        op.startswith(("Call.", "Tail."))
        for body in blocks.values()
        for _, op, _ in body
    )
    changed = True
    while changed:
        changed = False
        for b in reversed(blocks):
            now = set()
            for s in succ[b]:
                now.update(live[s])
                now.update(v for _, v in edges[b, s] if var(v))
            for d, op, a in reversed(blocks[b]):
                if d in skip:
                    continue
                if d:
                    now.discard(d)
                    for x in now:
                        graph[x].add(d)
                        graph[d].add(x)
                if op.startswith(("Call.", "Tail.")):
                    across.update(now)
                now.update(v for v in inputs(op, a) if var(v))
            if live[b] != now:
                live[b] = now
                changed = True

    if compact:
        # Keep a constant select's destination free to preload the default
        # before comparing. Both predicate inputs must survive that move.
        for d, (op, a, _) in ops.items():
            if op == "Select" and not any(map(var, a[1:])):
                for v in cond[a[0]]:
                    if var(v):
                        graph[d].add(v)
                        graph[v].add(d)

    # Merge compatible phi and zero-extension webs. Keep arguments precolored.
    group = {v: {v} for v in ops if v not in skip}

    def merge(d, v):
        if not var(v) or d not in group or v not in group:
            return
        union = group[d] | group[v]
        if len(union & args.keys()) > 1 or any(graph[x] & union for x in union):
            return
        for x in union:
            group[x] = union

    for d, values in phi.items():
        for v in values:
            merge(d, v)
    for d, (op, a, _) in ops.items():
        if op in ("ZExt", "SExt", "Trunc"):
            merge(d, a[0])
    if tune:
        # Keep the false operand in place when it dies at the select.
        for d, (op, a, _) in ops.items():
            if op == "Select":
                merge(d, a[2])
            elif op == "Modify":
                merge(d, a[0])
    regs = dict(args)
    if module:
        regs.update(module.addresses)
    # Reserve an even local pair for ldl/stl or emul and one correction word.
    wide = any(
        op in ("SMulShift", "LoadPair") for body in blocks.values() for _, op, _ in body
    )
    pool = ["g" + str(i) for i in range(8)] + [
        "r" + str(i) for i in range(4, 12 if wide or module else 16)
    ]

    # Reserve r3 for rematerialized addresses and r13 for indirect calls
    # or wide arithmetic. Scalar modules that need neither can reuse both.
    if (
        module
        and module.extra_locals
        and not wide
        and not module.addresses
        and not any(op.startswith("Call.ir_indirect") for op, _, _ in ops.values())
    ):
        pool.extend(("r3", "r13"))

    # Prefer the destination of the next ABI move when interference allows.
    hints = {}
    if module or advanced:
        for body in blocks.values():
            for d, op, a in body:
                if advanced and op == "Ret" and a and var(a[0]):
                    hints.setdefault(a[0], "g0")
                if op.startswith(("Call.", "Tail.")):
                    if compact and op == "Call.ir_error3":
                        # Favor argument registers at hot calls over diagnostics.
                        continue
                    passed = a[1:] if op.startswith("Call.ir_indirect") else a
                    for i, value in enumerate(passed):
                        if var(value):
                            hints.setdefault(value, f"g{i}")
                    if d:
                        hints.setdefault(d, "g0")

    products = {d for d, (op, _, _) in ops.items() if op == "Mul"} if jt else set()

    def assign(v):
        web = group[v]
        forbidden = {regs[y] for x in web for y in graph[x] if y in regs}
        color = next((args[x] for x in web if x in args), None)
        if web & products:
            forbidden.add("r3")
        if web & across:
            color = next(
                (r for r in pool if r.startswith("r") and r not in forbidden), None
            )
        elif not color:
            if web & products:
                color = next(
                    (r for r in pool if r.startswith("g") and r not in forbidden), None
                )
            if advanced:
                # A phi web can carry a call/return preference across edges.
                hint = next(
                    (h for x, h in hints.items() if x in web and h not in forbidden),
                    None,
                )
                color = hint or color
            color = color or hints.get(v)
            if not color or color in forbidden:
                color = next((r for r in pool if r not in forbidden), None)
        if not color or color in forbidden:
            raise Pressure()
        regs.update(dict.fromkeys(web, color))

    for v in args:
        assign(v)
    for v in sorted(
        group, key=lambda x: (x not in products, x not in hints, -len(graph[x]))
    ):
        if v not in regs:
            assign(v)
    # Hoisted constants must also survive calls. A parallel-copy scratch
    # must never coincide with an outgoing argument, even an unused global.
    pool = [
        r for r in pool if r not in regs.values() and (not nonleaf or r.startswith("r"))
    ]
    if not pool and not module:
        raise Pressure()
    tmp = "r12" if module else pool.pop()
    constants = {}

    def reg(x):
        if var(x):
            return regs[x]
        n = int(x)
        if 0 <= n < 32:
            return str(n)
        if extended:
            # Rematerialize a one-off literal only on its chosen path.
            if uses[x] == 1 and n & 0xFFFFFFFF != 0xFFFFFFFF:
                return module.literal(n)
            n &= 0xFFFFFFFF
        if n not in constants:
            if not pool:
                if module:
                    return module.literal(n)
                raise Pressure()
            constants[n] = pool.pop()
        return constants[n]

    def copies(edge):
        return parallel((regs[d], reg(v)) for d, v in edges[edge])

    def parallel(pairs):
        moves = {dst: src for dst, src in pairs if dst != src}
        result = []
        while moves:
            dst = next((x for x in moves if x not in moves.values()), None)
            if dst:
                result.append(f"mov {moves.pop(dst)},{dst}")
            else:
                x = next(iter(moves))
                result.append(f"mov {x},{tmp}")
                moves = {k: tmp if v == x else v for k, v in moves.items()}
        return result

    def label(b):
        return "L" + name + "_" + b

    body, extra = [], []

    def emit(s):
        body.append(s)

    def arithmetic(op, a, dst):
        x, y = a
        if op == "Add" and not var(y) and -31 <= int(y) < 0:
            return f"subo {-int(y)},{reg(x)},{dst}"
        if extended and op == "Add" and var(x) and not var(y) and not 0 <= int(y) < 32:
            if x in module.addresses:
                return f"lda {module.reference(x, int(y))},{dst}"
            disp = ((int(y) + 2**31) & 0xFFFFFFFF) - 2**31
            return f"lda {disp}({reg(x)}),{dst}"
        if op == "Add" and var(x) and not var(y) and 32 <= int(y) <= 4095:
            return f"lda {y}({reg(x)}),{dst}"
        return f"{alu[op]} {reg(y)},{reg(x)},{dst}"

    previous_guard = None
    if module and module.frame:
        emit(f"lda {module.frame}(sp),sp")
    saves = [(incoming, regs[v]) for v, incoming in args.items() if regs[v] != incoming]
    if compact:
        body.extend(
            jt_policy.saves(saves, module.save_args) if jt else module.save_args(saves)
        )
    else:
        for src, dst in saves:
            emit(f"mov {src},{dst}")

    order = order + [None]
    for i, b in enumerate(order[:-1]):
        emit(label(b) + ":")
        for d, op, a in blocks[b]:
            if d in skip or op in ("Arg", "Phi"):
                continue
            dst = regs.get(d)
            if op.startswith(("Call.", "Tail.")):
                target = "_" + op[5:]
                if module and op[5:] in (
                    "ir_indirect0",
                    "ir_indirect1",
                    "ir_indirect3",
                ):
                    ptr, *a = a
                    if a:
                        emit(f"mov {reg(ptr)},r13")
                        target = "(r13)"
                    else:
                        target = f"({reg(ptr)})"
                body.extend(parallel((f"g{i}", reg(v)) for i, v in enumerate(a)))
                if op.startswith("Tail."):
                    require(
                        not module or not module.frame,
                        "musttail with a live local frame",
                    )
                    emit(f"bx {target}")
                    break
                emit(f"callx {target}")
                if dst and dst != "g0":
                    emit(f"mov g0,{dst}")
            elif op == "SMulShift":
                x, y = map(reg, a[:2])
                shift = int(a[2])
                # emul is unsigned. Subtract the other operand from the
                # high half for each negative input, then extract bits k..k+31.
                emit(f"emul {x},{y},r12")
                for lhs, rhs in ((x, y), (y, x)):
                    emit(f"shri 31,{lhs},r14")
                    emit(f"and {rhs},r14,r14")
                    emit("subo r14,r13,r13")
                emit(f"shlo {32 - shift},r13,r13")
                emit(f"shro {shift},r12,r12")
                emit(f"or r12,r13,{dst}")
            elif op in CMP:
                x, y = map(reg, a)
                prefix = "cmpi" if op.startswith("S") else "cmpo"
                emit(f"{prefix} {x},{y}")
                emit(
                    f"sel{CMP[op]} 0,1,{dst}"
                    if jt and jt_policy.issue("sel") <= jt_policy.issue("test")
                    else f"test{CMP[op]} {dst}"
                )
            elif op == "Modify":
                old, new, mask = map(reg, a)
                if dst != old:
                    if dst == new:
                        emit(f"mov {new},{tmp}")
                        new = tmp
                    emit(f"mov {old},{dst}")
                emit(f"modify {mask},{new},{dst}")
            elif op in alu:
                emit(arithmetic(op, a, dst))
            elif op in ("ZExt", "SExt", "Trunc"):
                if dst != reg(a[0]):
                    emit(f"mov {reg(a[0])},{dst}")
            elif op in loads or op in stores or op in ("LoadPair", "StorePair"):
                p, scale, disp = addr[a[0]]
                if module and p[0] in module.addresses:
                    ref = module.reference(p[0], disp)
                else:
                    ref = (str(disp) if disp else "") + "(" + reg(p[0]) + ")"
                if len(p) == 2:
                    ref += "[" + reg(p[1]) + "*" + str(scale) + "]"
                if op == "LoadPair":
                    emit(f"ldl {ref},r12")
                elif op == "StorePair":
                    emit(f"stl r12,{ref}")
                elif op in loads:
                    emit(f"{loads[op]} {ref},{dst}")
                else:
                    val = reg(a[1])
                    if val.isdigit():
                        emit(f"mov {val},{tmp}")
                        val = tmp
                    emit(f"{stores[op]} {val},{ref}")
            elif op == "Select":
                test, yes, no = a
                mode, pair, _ = ops[test]
                x, y = map(reg, pair)
                suffix = CMP[mode]
                if jt and jt_policy.prefer_select():
                    prefix = "cmpi" if mode.startswith("S") else "cmpo"
                    emit(f"{prefix} {x},{y}")
                    emit(f"sel{suffix} {reg(no)},{reg(yes)},{dst}")
                    continue
                if y.isdigit():
                    x, y, suffix = y, x, SWAP[suffix]
                require(not y.isdigit(), pair)
                take = label("select" + d[1:])
                prefix = "cmpib" if mode.startswith("S") else "cmpob"
                if (
                    tune
                    and mode == "Slt"
                    and pair[1] == "0"
                    and (yes, no) == ("-1", "1")
                ):
                    emit(f"shri 31,{reg(pair[0])},{dst}")
                    emit(f"or 1,{dst},{dst}")
                    continue
                if test in guarded:
                    kind, operands = guarded[test]
                    update = arithmetic(kind, operands, dst)
                    if reg(no) == dst:
                        # Two adjacent in-place updates can share the skip
                        # branch if the first didn't change the comparison.
                        guard = f"{prefix}{module.inverse[suffix]} {x},{y}"
                        if previous_guard and previous_guard[:2] == (guard, len(body)):
                            take = previous_guard[2]
                            body.pop()
                        else:
                            emit(f"{guard},{take}")
                        emit(update)
                        emit(take + ":")
                        previous_guard = (
                            (guard, len(body), take) if dst not in (x, y) else None
                        )
                    else:
                        emit(f"{prefix}{suffix} {x},{y},{take}")
                        emit(f"mov {reg(no)},{dst}")
                        emit(f"b {take}_done")
                        emit(take + ":")
                        emit(update)
                        emit(take + "_done:")
                    continue
                if compact and dst not in (x, y, reg(yes), reg(no)):
                    emit(f"mov {reg(no)},{dst}")
                    emit(f"{prefix}{module.inverse[suffix]} {x},{y},{take}")
                    emit(f"mov {reg(yes)},{dst}")
                    emit(take + ":")
                    continue
                if module and dst in (reg(yes), reg(no)):
                    if dst == reg(no):
                        suffix = module.inverse[suffix]
                        yes, no = no, yes
                    emit(f"{prefix}{suffix} {x},{y},{take}")
                    emit(f"mov {reg(no)},{dst}")
                    emit(take + ":")
                    continue
                emit(f"{prefix}{suffix} {x},{y},{take}")
                emit(f"mov {reg(no)},{dst}")
                emit(f"b {take}_done")
                emit(take + ":")
                emit(f"mov {reg(yes)},{dst}")
                emit(take + "_done:")
            elif op in ("Br", "CondBr"):
                if op == "CondBr":
                    test, t, f = a
                    mode, pair, _ = ops[test]
                    x, y = map(reg, cond[test] + (["0"] if test in bits else []))
                    suffix = CMP[mode]
                    if y.isdigit():
                        x, y, suffix = y, x, SWAP[suffix]
                    require(not y.isdigit(), pair)
                    flip = (
                        module
                        and t == order[i + 1]
                        and not copies((b, t))
                        and not copies((b, f))
                    )
                    if flip or (jt and t == order[i + 1]):
                        t, f = f, t
                        suffix = jt_policy.INVERSE[suffix]
                    patch = copies((b, t))
                    target = label(t)
                    if patch:
                        target = label(b + "_taken")
                        extra.extend([target + ":", *patch, "b " + label(t)])
                    prefix = "cmpib" if mode.startswith("S") else "cmpob"
                    if test in bits:
                        opbit = "bbc" if suffix == "e" else "bbs"
                        emit(f"{opbit} {bits[test]},{y},{target}")
                    else:
                        emit(f"{prefix}{suffix} {x},{y},{target}")
                else:
                    f = a[-1]
                body.extend(copies((b, f)))
                if f != order[i + 1]:
                    emit("b " + label(f))
            elif op == "Ret":
                if a and reg(a[0]) != "g0":
                    emit(f"mov {reg(a[0])},g0")
                emit("ret")
            else:
                raise ValueError("unsupported operation " + op)
    init = [f"ldconst 0x{v & 0xFFFFFFFF:x},{r}" for v, r in constants.items()]
    if jt:
        body = jt_policy.share_tests(body)
    if module:
        body = module.finish(body + extra)
        extra = []
    if jt:
        free = [r for r in pool if r.startswith("r") and 4 <= int(r[1:]) <= 11]
        from jt_data import version

        if advanced:
            body = jt_next.unroll(jt_next.strength(body), extra)
            if ordinary:
                body = jt_next.forward(body)
                if free:
                    body = jt_next.zeros(body, free[0], name)
        if not volatile_bytes:
            body = jt_policy.costed_loops(version(body, free), free)
    return "\n".join(
        [".align 4", ".globl _" + name, "_" + name + ":", *init, *body, *extra]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ir", type=Path)
    parser.add_argument(
        "exports",
        nargs="+",
        help="name:signature where p=pointer, i=32-bit word, optional ->p returns a pointer argument",
    )
    parser.add_argument(
        "--internal",
        action="store_true",
        help="compile named FTLC definitions directly",
    )
    parser.add_argument(
        "--import-word",
        action="append",
        default=[],
        dest="imports",
        help="allow a direct word-returning callee name:signature",
    )
    parser.add_argument(
        "--schedule",
        action="store_true",
        help="test independent index updates between byte loads",
    )
    parser.add_argument(
        "--jt", action="store_true", help="enable experimental 80960JT speed policies"
    )
    parser.add_argument(
        "--profile", type=Path, help="JT branch counts JSON by export and source block"
    )
    parser.add_argument(
        "--jt-next", action="store_true", help="opt in to the next JT passes"
    )
    a = parser.parse_args()
    a.jt = a.jt or a.jt_next
    text = a.ir.read_text()
    output = [".text"]
    seen = set()
    item = "imports"
    try:
        profile = {}
        if a.profile:
            require(a.jt, "--profile requires --jt")
            profile = json.loads(a.profile.read_text())
            require(
                isinstance(profile, dict)
                and set(profile) <= {x.split(":")[0] for x in a.exports}
                and all(isinstance(v, dict) for v in profile.values()),
                "invalid JT profile exports",
            )
        imports = dict(x.split(":") for x in a.imports)
        require(len(imports) == len(a.imports), "duplicate import")
        for item in a.exports:
            name, abi = item.split(":")
            require(name not in seen, "duplicate export")
            seen.add(name)
            output.append(
                compile_one(
                    text,
                    name,
                    abi,
                    a.internal,
                    imports,
                    a.schedule,
                    jt=a.jt,
                    jt_next=a.jt_next,
                    profile=profile.get(name),
                )
            )
    except (ValueError, KeyError, IndexError, OSError) as error:
        parser.error(f"{item}: {error}")
    print("\n".join(output))
