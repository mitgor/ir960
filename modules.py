"""Word lowering for separately compiled, audited FTLC modules.

The module driver identifies reviewed definitions by hash including their named
relocations. Only pointer arithmetic and word-sized integer computations are
allowed to lose high bits here. This mode is separate from the public CLI.
"""

import hashlib
import re
from collections import Counter

from ir960 import ALU, CMP, LOAD, STORE, emit_registers
from validate import parse, require


def definition(text, name):
    """Resolve numeric FTLC IDs before checking the reviewed body."""
    g = dict(re.findall(r"^global (#\d+) (.+)$", text, re.M))
    s = dict(re.findall(r"^string (#\d+) ([0-9a-f]+)$", text, re.M))
    (body,) = re.findall(r"^func " + re.escape(name) + r"\(.*?^}", text, re.M | re.S)
    body = re.sub(r"GlobalAddr (#\d+)", lambda m: "GlobalAddr " + g[m[1]], body)
    return re.sub(r"StrAddr (#\d+)", lambda m: "StrAddr " + s[m[1]], body)


def merge_words(text):
    """Collapse parallel word and address induction variables.

    Refine equivalence classes within a block until all inputs agree, including
    loop backedges. Phi keys include predecessor labels. Loads and calls always
    have distinct identities. Only the earlier definition can replace a later one.
    """
    lines = text.splitlines()
    copies = dict(re.findall(r"^  (%\d+):i32 = Copy (%\d+)$", text, re.M))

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
            key = (b, map_values(expression, lambda v: classes.get(v, v)))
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
    inverse = {"e": "ne", "ne": "e", "l": "ge", "le": "g", "g": "le", "ge": "l"}
    tables = (
        {**ALU, "SDiv": "divi", "UDiv": "divo"},
        {**LOAD, "Load.i16": "ldos", "Load.si16": "ldis"},
        {**STORE, "Store.i16": "stos"},
    )

    def __init__(self):
        self.addresses = {}
        self.values = {}
        self.frame = 0
        self.data = []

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
        return f"{ref}+{disp}" if disp else ref

    def finish(self, lines):
        # Rematerialize a relocation or a large constant at its use. In
        # particular, edge copies must execute only on the chosen edge.
        result = []
        for line in lines:
            if (
                not self.frame
                and line == "ret"
                and result
                and result[-1].startswith("callx ")
            ):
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
            re.findall(r"^  (%\d+):i32 = ((?:" + "|".join(CMP) + r") .*)$", body, re.M)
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
        counter = max(int(x[1:]) for x in counts) + 1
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
        return emit_registers(name, parsed, False, self)
