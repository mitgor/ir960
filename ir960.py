"""Experimental scalar i960 backend for FTLC 0.4.28 --emit-ir reactor exports.

The caller supplies a word/pointer ABI. FTLC represents wasm32 addresses as
i64 inside the optimizer. Only low-word address arithmetic is supported.
"""

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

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


def var(x):
    return x.startswith("%")


def require(ok, what):
    if not ok:
        raise ValueError(f"unsupported IR or ABI: {what}")


def compile_one(text, name, abi):
    require(re.fullmatch(r"\w+", name) and re.fullmatch("[pi]{0,8}", abi), name)
    match = re.search(
        r"^func __ftl_export\." + name + r"\(([^)]*)\) -> (i32|void) \{\n(.*?)^\}",
        text,
        re.MULTILINE | re.DOTALL,
    )
    require(match, name)
    require(match[1] == ", ".join("i64" if t == "p" else "i32" for t in abi), abi)
    blocks, ops, args, phi, edges, succ = {}, {}, {}, {}, defaultdict(list), {}
    for line in match[3].splitlines():
        if line.startswith("b"):
            b = line.split(":")[0]
            blocks[b] = []
            continue
        m = re.fullmatch(
            r"  (?:(%\d+):(i32|i64) = )?([\w.]+)(?:!t\d+)?(?: (.*))?", line
        )
        require(m, line)
        dst, ty, op, tail = m.groups()
        if op in ("Syscall.read4", "Syscall.write4"):
            require(tail.startswith("0, "), line)
            tail = tail[3:]
            if op == "Syscall.read4":
                op, ty = "Load.i32", "i32"
            else:
                op, ty, dst = "Store.i32", None, None
        if ty == "i64":
            require(op in ("Arg", "Phi", "Add", "ZExt", "Load.i8", "Shl"), line)
        a = tail.split(", ") if tail else []
        if op == "Phi":
            phi[dst] = []
            for entry in a:
                pred, val = re.fullmatch(r"\[(b\d+): ([-%0-9]+)\]", entry).groups()
                edges[pred, b].append((dst, val))
                phi[dst].append(val)
            a = []
        if op == "Arg":
            args[dst] = "g" + tail[1:]
        if dst:
            ops[dst] = op, a, ty
        if op in ("CondBr", "Br", "Ret"):
            succ[b] = [v for v in a if v.startswith("b")]
        blocks[b].append((dst, op, a))

    # On a word-only ABI, extension/truncation pairs are register aliases.
    alias = {
        d: a[0]
        for d, (op, a, _) in ops.items()
        if op in ("ZExt", "Trunc") and var(a[0])
    }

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
    bits = {}

    def address(p):
        displacement, scale = 0, 1
        op, a, _ = ops[p]
        if op == "Add" and var(a[0]) and not var(a[1]) and 0 <= int(a[1]) <= 4095:
            displacement = int(a[1])
            p = a[0]
            op, a, _ = ops[p]
        parts = [p]
        if op == "Add" and all(map(var, a)):
            base, index = a
            mode, shift, _ = ops[index]
            if mode == "Shl" and shift[1] in ("1", "2", "3") and var(shift[0]):
                index, scale = shift[0], 1 << int(shift[1])
            parts = [base, index]
        return parts, scale, displacement

    for body in blocks.values():
        for d, op, a in body:
            if op in LOAD or op in STORE:
                require(var(a[0]), a)
                addr[a[0]] = address(a[0])
            if op == "CondBr":
                test = a[0]
                mode, pair, _ = ops[test]
                require(mode in CMP and uses[test] == 1, test)
                cond[test] = pair
                if (
                    mode in ("Eq", "Ne")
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
                skip.add(test)

    def inputs(op, a):
        if op in LOAD or op in STORE:
            return addr[a[0]][0] + a[1:]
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

    # Phi uses are live on their incoming edge, never on every predecessor.
    live = {b: set() for b in blocks}
    graph = defaultdict(set)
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
                now.update(v for v in inputs(op, a) if var(v))
            if live[b] != now:
                live[b] = now
                changed = True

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
        if op in ("ZExt", "Trunc"):
            merge(d, a[0])
    regs = dict(args)
    pool = ["g" + str(i) for i in range(8)] + ["r" + str(i) for i in range(4, 16)]

    def assign(v):
        web = group[v]
        forbidden = {regs[y] for x in web for y in graph[x] if y in regs}
        color = next((args[x] for x in web if x in args), None)
        if not color:
            color = next((r for r in pool if r not in forbidden), None)
        require(color and color not in forbidden, "register pressure")
        regs.update(dict.fromkeys(web, color))

    for v in args:
        assign(v)
    for v in sorted(group, key=lambda x: -len(graph[x])):
        if v not in regs:
            assign(v)
    pool = [r for r in pool if r not in regs.values()]
    require(pool, "no parallel-copy temporary")
    tmp = pool.pop()
    constants = {}

    def reg(x):
        if var(x):
            return regs[x]
        n = int(x)
        if 0 <= n < 32:
            return str(n)
        if n not in constants:
            require(pool, "constant pressure")
            constants[n] = pool.pop()
        return constants[n]

    def copies(edge):
        moves = {regs[d]: reg(v) for d, v in edges[edge] if regs[d] != reg(v)}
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

    label = lambda b: "L" + name + "_" + b
    body, extra = [], []

    def emit(s):
        body.append(s)

    order = list(blocks) + [None]
    for i, b in enumerate(blocks):
        emit(label(b) + ":")
        for d, op, a in blocks[b]:
            if d in skip or op in ("Arg", "Phi"):
                continue
            dst = regs.get(d)
            if op in ALU:
                x, y = a
                if op == "Add" and not var(y) and -31 <= int(y) < 0:
                    emit(f"subo {-int(y)},{reg(x)},{dst}")
                elif op == "Add" and var(x) and not var(y) and 32 <= int(y) <= 4095:
                    emit(f"lda {y}({reg(x)}),{dst}")
                else:
                    emit(f"{ALU[op]} {reg(y)},{reg(x)},{dst}")
            elif op in ("ZExt", "Trunc"):
                if dst != reg(a[0]):
                    emit(f"mov {reg(a[0])},{dst}")
            elif op in LOAD or op in STORE:
                p, scale, disp = addr[a[0]]
                ref = (str(disp) if disp else "") + "(" + reg(p[0]) + ")"
                if len(p) == 2:
                    ref += "[" + reg(p[1]) + "*" + str(scale) + "]"
                if op in LOAD:
                    emit(f"{LOAD[op]} {ref},{dst}")
                else:
                    val = reg(a[1])
                    if val.isdigit():
                        emit(f"mov {val},{tmp}")
                        val = tmp
                    emit(f"{STORE[op]} {val},{ref}")
            elif op in ("Br", "CondBr"):
                if op == "CondBr":
                    test, t, f = a
                    mode, pair, _ = ops[test]
                    x, y = map(reg, cond[test] + (["0"] if test in bits else []))
                    suffix = CMP[mode]
                    if y.isdigit():
                        x, y, suffix = y, x, SWAP[suffix]
                    require(not y.isdigit(), pair)
                    patch = copies((b, t))
                    target = label(t)
                    if patch:
                        target = label(b + "_taken")
                        extra.extend([target + ":", *patch, "b " + label(t)])
                    prefix = "cmpib" if mode.startswith("S") else "cmpob"
                    if test in bits:
                        opbit = "bbc" if mode == "Eq" else "bbs"
                        emit(f"{opbit} {bits[test]},{y},{target}")
                    else:
                        emit(f"{prefix}{suffix} {x},{y},{target}")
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
    return "\n".join(
        [".align 4", ".globl _" + name, "_" + name + ":", *init, *body, *extra]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ir", type=Path)
    parser.add_argument(
        "exports", nargs="+", help="name:signature where p=pointer, i=32-bit word"
    )
    a = parser.parse_args()
    text = a.ir.read_text()
    print(".text")
    for item in a.exports:
        print(compile_one(text, *item.split(":")))
