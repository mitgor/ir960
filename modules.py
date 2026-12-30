"""Word lowering for separately compiled, audited FTLC modules.

The module driver identifies reviewed definitions by hash including their named
relocations. Only pointer arithmetic and word-sized integer computations are
allowed to lose high bits here. This mode is separate from the public CLI.
"""

import hashlib
import re
from collections import Counter
from typing import ClassVar

from ir960 import ALU, CMP, LOAD, STORE, emit_registers
from validate import RETURNS_TWICE, parse, require


def definition(text, name):
    """Resolve numeric FTLC IDs before checking the reviewed body."""

    def bindings(kind, pattern):
        entries = re.findall(
            r"^" + kind + r" (#\d+) (" + pattern + r")$", text, re.MULTILINE
        )
        values = dict(entries)
        require(len(values) == len(entries), f"duplicate {kind} ID")
        return values

    symbols = {
        "GlobalAddr": bindings("global", r".+"),
        "StrAddr": bindings("string", r"[0-9a-f]+"),
    }

    def resolve(m):
        kind, key = m.groups()
        require(key in symbols[kind], f"{name} unresolved {kind} {key}")
        return kind + " " + symbols[kind][key]

    (body,) = re.findall(
        r"^func " + re.escape(name) + r"\(.*?^}", text, re.MULTILINE | re.DOTALL
    )
    return re.sub(r"(GlobalAddr|StrAddr) (#\d+)", resolve, body)


def merge_words(text):
    """Collapse parallel word and address induction variables.

    Refine equivalence classes within a block until all inputs agree, including
    loop backedges. Phi keys include predecessor labels. Loads and calls always
    have distinct identities. Only the earlier definition can replace a later one.
    """
    lines = text.splitlines()
    copies = dict(re.findall(r"^  (%\d+):i32 = Copy (%\d+)$", text, re.MULTILINE))

    def root(v):
        while v in copies:
            v = copies[v]
        return v

    def map_values(row, lookup):
        return re.sub(r"%\d+", lambda m: lookup(m[0]), row)

    definitions = {}
    block = None
    for line in lines:
        if line.startswith("b"):
            block = line.split(":")[0]
        if m := re.fullmatch(r"  (%\d+):i32 = ((?:Phi|Add|Sub) .*)", line):
            definitions[m[1]] = (block, map_values(m[2], root))
    classes = dict.fromkeys(definitions, "*")
    while True:
        first = {}
        refined = {}
        for d, (b, expression) in definitions.items():
            key = (
                b,
                map_values(expression, lambda v, classes=classes: classes.get(v, v)),
            )
            refined[d] = first.setdefault(key, d)
        if refined == classes:
            break
        classes = refined
    result = []
    for line in lines:
        if m := re.match(r"  (%\d+):i32 = ", line):
            d = m[1]
            if d in copies or classes.get(d, d) != d:
                continue
        result.append(map_values(line, lambda v: classes.get(root(v), root(v))))
    return "\n".join(result) + "\n"


class Module:
    inverse: ClassVar = {
        "e": "ne",
        "ne": "e",
        "l": "ge",
        "le": "g",
        "g": "le",
        "ge": "l",
    }
    tables = (
        {**ALU, "SDiv": "divi", "UDiv": "divo"},
        {**LOAD, "Load.i16": "ldos", "Load.si16": "ldis"},
        {**STORE, "Store.i16": "stos"},
    )

    def __init__(
        self,
        *,
        tune=False,
        compact=False,
        extended=False,
        distinct_words=(),
        extra_locals=False,
        jt=False,
    ):
        self.jt = jt
        self.extra_locals = extra_locals
        self.distinct_words = frozenset(distinct_words)
        self.extended = extended
        self.compact = compact or extended
        self.tune = tune or self.compact
        self.addresses = {}
        self.values = {}
        self.frame = 0
        self.data = []

    def forward_checked_words(self, parsed):
        """Keep checked globals on the fast edge, reload after a diagnostic.

        Only direct, non-aliasing ordinary words listed by the module driver
        are eligible. The diagnostic may return and change any global.
        """
        blocks, ops, _, phi, edges, succ = parsed
        parents = {b: [] for b in blocks}
        for b, targets in succ.items():
            for t in targets:
                parents[t].append(b)
        words = {}
        for v, token in self.addresses.items():
            _, symbol = self.values[token]
            if symbol in self.distinct_words:
                words[v] = symbol

        fresh = max(int(v[1:]) for v in ops) + 1
        available = {}
        for b, body in blocks.items():
            pred = parents[b]
            seen = available.get(pred[0], {}).copy() if len(pred) == 1 else {}
            pending = {}
            if len(pred) == 2:
                for fast, slow in (pred, pred[::-1]):
                    if (
                        succ[slow] == [b]
                        and set(succ[fast]) == {slow, b}
                        and len(blocks[slow]) >= 2
                        and blocks[slow][-2][1] == "Call.ir_error3"
                    ):
                        # Both incoming edges end here. A direct global
                        # address can be rematerialized on the slow edge.
                        pending = available.get(fast, {}).copy()
                        break
            prefix = []
            kept = []
            for d, op, a in body:
                symbol = words.get(a[0]) if a else None
                if op.startswith(("Call.", "Tail.")) or op in self.tables[2]:
                    if op == "Store.i32" and symbol:
                        pending.pop(symbol, None)
                        seen.pop(symbol, None)
                    else:
                        pending.clear()
                        seen.clear()
                if op in ("Load.si32", "Load.i32") and symbol:
                    seen[symbol] = d
                    if symbol in pending:
                        v = pending.pop(symbol)
                        reload = f"%{fresh}"
                        fresh += 1
                        blocks[slow].insert(-1, (reload, op, a))
                        ops[reload] = ops[d]
                        prefix.append((d, "Phi", []))
                        ops[d] = ("Phi", [], "i32")
                        phi[d] = [v, reload]
                        edges[fast, b].append((d, v))
                        edges[slow, b].append((d, reload))
                        continue
                kept.append((d, op, a))
            blocks[b] = prefix + kept
            available[b] = seen

    def repeated_loads(self, blocks, succ):
        """Forward ordinary loads along single-predecessor paths only.

        These reviewed modules contain no volatile or atomic loads. Any
        intervening write or call kills all available values, including
        stores through pointers with unknown aliasing.
        """
        parents = {b: [] for b in blocks}
        for b, targets in succ.items():
            for t in targets:
                parents[t].append(b)
        available = {}
        aliases = {}
        for b, body in blocks.items():
            pred = parents[b]
            seen = available.get(pred[0], {}).copy() if len(pred) == 1 else {}
            for d, op, a in body:
                if op in self.tables[2] or op.startswith(("Call.", "Tail.")):
                    seen.clear()
                elif op in self.tables[1]:
                    prev = seen.setdefault((op, a[0]), d)
                    if prev != d:
                        aliases[d] = prev
            available[b] = seen
        return aliases

    def layout(self, blocks, succ):
        """Place straight-line updates before their loop test.

        For [header, update, exit], enter once with a jump to header.
        The backedge can then use the inverted exit test and fall through
        to exit. The emitter still performs parallel copies on each edge.
        """
        order = list(blocks)
        for i in range(1, len(order) - 2):
            header, update, exit_block = order[i : i + 3]
            if succ[header] == [exit_block, update] and succ[update] == [header]:
                order[i : i + 2] = [update, header]
        if self.compact:
            # A diamond whose false arm currently jumps over the true arm
            # can fall through to the join. Keep the taken edge out of line.
            cold = set()
            for i in range(len(order) - 3):
                head, fall, taken, join = order[i : i + 4]
                if succ[head] == [taken, fall] and succ[fall] == succ[taken] == [join]:
                    cold.add(taken)
                if (
                    self.extended
                    and len(succ[head]) == 2
                    and set(succ[head]) == {fall, join}
                    and succ[fall] == succ[taken] == [join]
                ):
                    cold.add(taken)
            order.sort(key=lambda b: b in cold)
        return order

    @staticmethod
    def combine_masks(blocks, ops, uses, skip):
        """Recognize (x & ~mask) | (y & mask) before register allocation."""
        for body in blocks.values():
            for i, (d, op, a) in enumerate(body):
                if op != "Or" or not all(v in ops and uses[v] == 1 for v in a):
                    continue
                (left, x, _), (right, y, _) = map(ops.get, a)
                if (
                    left != "And"
                    or right != "And"
                    or x[1].startswith("%")
                    or y[1].startswith("%")
                ):
                    continue
                if (int(x[1]) ^ int(y[1])) & 0xFFFFFFFF != 0xFFFFFFFF:
                    continue
                args = [x[0], y[0], y[1]]
                skip.update(a)
                body[i] = d, "Modify", args
                ops[d] = "Modify", args, ops[d][2]

    @staticmethod
    def save_args(moves):
        # The input globals and saved locals are disjoint. A movt starts
        # on a quad boundary and a movl on a pair boundary.
        for n, op in ((3, "movt"), (2, "movl")):
            if moves[:n] == [(f"g{i}", f"r{i + 4}") for i in range(n)]:
                return [f"{op} g0,r4"] + [f"mov {src},{dst}" for src, dst in moves[n:]]
        return [f"mov {src},{dst}" for src, dst in moves]

    def literal(self, n):
        return self.token("ldconst", f"0x{n & 0xFFFFFFFF:x}")

    def token(self, op, source):
        token = f"@{len(self.values)}"
        self.values[token] = (op, source)
        return token

    def reference(self, key, disp):
        _, ref = self.values[self.addresses[key]]
        if ref.endswith("(fp)"):
            return f"{int(ref[:-4]) + disp}(fp)"
        return f"{ref}{disp:+d}" if disp else ref

    def finish(self, lines):
        # Rematerialize a relocation or a large constant at its use. In
        # particular, edge copies must execute only on the chosen edge.
        result = []
        if self.extended:
            # Cache a repeated symbol operand (such as the list sentinel)
            # in r3, outside the allocator and the copy scratch registers.
            tokens = Counter(
                t
                for line in lines
                for t in re.findall(r"@\d+", line)
                if self.values[t][0] == "lda"
            )
            if tokens and tokens.most_common(1)[0][1] > 1:
                key = tokens.most_common(1)[0][0]
                result.append(f"lda {self.values[key][1]},r3")
                lines = [re.sub(key + r"\b", "r3", line) for line in lines]
        barriers = {"callx _" + name[5:] for name in RETURNS_TWICE}
        tail_ok = not self.frame and barriers.isdisjoint(lines)
        for line in lines:
            if tail_ok and line == "ret" and result and result[-1].startswith("callx "):
                result[-1] = "bx " + result[-1][6:]
                continue
            if m := re.fullmatch(r"mov (@\d+),(\w+)", line):
                op, ref = self.values[m[1]]
                result.append(f"{op} {ref},{m[2]}")
                continue
            for i, token in enumerate(re.findall(r"@\d+", line)):
                require(i < 2, line)
                op, ref = self.values[token]
                result.append(f"{op} {ref},r{14 + i}")
                line = line.replace(token, f"r{14 + i}", 1)
            result.append(line)
        return result + self.data

    def compile(self, body, name, abi, digest, imports, symbols):
        require(
            hashlib.sha256(body.encode()).hexdigest() == digest,
            f"unreviewed module body for {name}",
        )
        params = ", ".join("i64" if kind == "p" else "i32" for kind in abi)
        require(
            re.fullmatch(r"[pi]{0,8}", abi)
            and body.startswith(f"func {name}({params}) -> "),
            name,
        )
        require("GlobalAddr __ftl_weak." not in body, f"{name} unresolved weak import")
        # i64 is FTLC's internal address type. Restrict this conversion to
        # the reviewed low-word operations and reject true wide accesses.
        require(
            not re.search(r"(?:Load\.s?i64|Store\.i64|:i64 = (?:Sar|Shr))", body), name
        )
        body = re.sub(r"\bi64\b", "i32", body)
        body = re.sub(r"= (?:SExt|ZExt|Trunc) ", "= Copy ", body)
        body = body.replace("= Neg ", "= Sub 0, ")
        # Duplicate a shared comparison at its consumers so each can
        # lower to a fused compare-and-branch without a test register.
        predicates = dict(
            re.findall(
                r"^  (%\d+):i32 = ((?:" + "|".join(CMP) + r") .*)$", body, re.MULTILINE
            )
        )
        counts = Counter(re.findall(r"%\d+", body))
        conditions = Counter(re.findall(r"(?:Select|CondBr) (%\d+),", body))
        shared = {
            v
            for v in predicates
            if conditions[v] > 1 and counts[v] == conditions[v] + 1
        }
        seen = {}
        aliases = {}
        args = []
        lines = []
        counter = max((int(x[1:]) for x in counts), default=-1) + 1
        for line in body.splitlines():
            if line.startswith("b"):
                seen.clear()
            if " = Arg " in line:
                args.append(line)
                continue
            if m := re.fullmatch(
                r"  (%\d+):i32 = (Alloca|GlobalAddr|StrAddr) (\S+)", line
            ):
                d, kind, v = m.groups()
                if kind == "Alloca":
                    size = int(v[1:])
                    require(0 < size <= 4032 - self.frame, line)
                    ref = f"{64 + self.frame}(fp)"
                    self.frame += (size + 63) & -64
                elif kind == "StrAddr":
                    ref = f"L{name}_str{d[1:]}"
                    self.data.extend(
                        [
                            ref + ":",
                            ".byte " + ",".join(map(str, bytes.fromhex(v) + b"\0")),
                        ]
                    )
                else:
                    require(re.fullmatch(r"[A-Za-z_]\w*(?:\.\d+)?", v), v)
                    ref = symbols.get(v, "_" + v)
                self.addresses[d] = self.token("lda", ref)
                line = f"  {d}:i32 = Address"
            if m := re.match(r"  (%\d+):i32 = (.*)", line):
                d, expression = m.groups()
                if d in shared:
                    continue
                # The word conversion can make two selects identical.
                if expression.startswith("Select "):
                    if expression in seen:
                        aliases[d] = seen[expression]
                        continue
                    seen[expression] = d
            if m := re.search(r"(?:Select|CondBr) (%\d+),", line):
                test = m[1]
                if counts[test] > 2 or not re.search(
                    r" " + test + r":i32 = (" + "|".join(CMP) + r") ", body
                ):
                    predicate = predicates[test] if test in shared else f"Ne {test}, 0"
                    lines.append(f"  %{counter}:i32 = {predicate}")
                    line = line.replace(test + ",", f"%{counter},", 1)
                    counter += 1
            lines.append(line)
        lines[2:2] = args
        normalized = re.sub(
            r"%\d+", lambda m: aliases.get(m[0], m[0]), "\n".join(lines) + "\n"
        )
        parsed = parse(
            merge_words(normalized),
            name,
            "i" * len(abi),
            True,
            imports,
            self.tables[0],
            CMP,
            *self.tables[1:],
            module=True,
        )
        if self.compact and self.distinct_words:
            self.forward_checked_words(parsed)
        return emit_registers(
            name,
            parsed,
            False,
            self,
            jt=self.jt,
            volatile_bytes="Syscall.volatile_write1 " in body,
        )
