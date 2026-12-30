"""Conservative i960 stack lowering for calls and exhausted register pools.

Place every SSA definition in a word slot above the 64-byte register frame.
No global register has to survive a call. Stage all phi inputs before rewriting
destinations, including a permutation on a loop backedge.
"""

from validate import require, var


def emit_stack(name, parsed, alu, cmp, loads, stores):
    blocks, ops, args, _, edges, _ = parsed
    slots = {v: 64 + i * 4 for i, v in enumerate(ops)}
    scratch = 64 + 4 * len(slots)
    edge_size = max(map(len, edges.values()), default=0)
    size = (4 * (len(slots) + edge_size) + 63) & ~63
    require(size <= 4032, f"{name} spill frame exceeds 4032 bytes")
    lines = [".align 4", ".globl _" + name, "_" + name + ":", f"lda {size}(sp),sp"]
    emit = lines.append

    def label(s):
        return f"L{name}_{s}"

    def read(v, reg):
        if var(v):
            emit(f"ld {slots[v]}(fp),{reg}")
        else:
            emit(f"ldconst 0x{int(v) & 0xFFFFFFFF:x},{reg}")

    def jump(b, target):
        pairs = edges[b, target]
        for i, (_, v) in enumerate(pairs):
            read(v, "r4")
            emit(f"st r4,{scratch + 4 * i}(fp)")
        for i, (d, _) in enumerate(pairs):
            emit(f"ld {scratch + 4 * i}(fp),r4")
            emit(f"st r4,{slots[d]}(fp)")
        emit("b " + label(target))

    for v, reg in args.items():
        emit(f"st {reg},{slots[v]}(fp)")
    for b, body in blocks.items():
        emit(label(b) + ":")
        for d, op, a in body:
            if op in ("Arg", "Phi"):
                continue
            if op == "Br":
                jump(b, a[0])
                continue
            if op == "CondBr":
                read(a[0], "r4")
                take = label(b + "_true")
                emit(f"cmpobne 0,r4,{take}")
                jump(b, a[2])
                emit(take + ":")
                jump(b, a[1])
                continue
            if op == "Ret":
                if a:
                    read(a[0], "g0")
                emit("lda 64(fp),sp")
                emit("ret")
                continue
            if op.startswith("Tail."):
                raise ValueError("musttail requires a spill-free register frame")
            if op.startswith("Call."):
                for i, v in enumerate(a):
                    read(v, f"g{i}")
                emit(f"callx _{op[5:]}")
                emit(f"st g0,{slots[d]}(fp)")
                continue
            read(a[0], "r4")
            if len(a) > 1:
                read(a[1], "r5")
            if op in alu:
                emit(f"{alu[op]} r5,r4,r4")
            elif op in cmp:
                end = label("cmp" + d[1:])
                prefix = "cmpib" if op.startswith("S") else "cmpob"
                emit("mov 1,r6")
                emit(f"{prefix}{cmp[op]} r4,r5,{end}")
                emit("mov 0,r6")
                emit(end + ":")
                emit("mov r6,r4")
            elif op == "Select":
                end = label("sel" + d[1:])
                emit(f"cmpobne 0,r4,{end}")
                read(a[2], "r5")
                emit(end + ":")
                emit("mov r5,r4")
            elif op in loads:
                emit(f"{loads[op]} (r4),r4")
            elif op in stores:
                emit(f"{stores[op]} r5,(r4)")
                continue
            else:
                require(op in ("Trunc", "SExt", "ZExt"), f"{b} {op}")
            emit(f"st r4,{slots[d]}(fp)")
    return "\n".join(lines)
