"""Late lowerings specific to the reviewed workspace and ready-list loops."""

import hashlib

# The rewrites depend on exact registers, control flow and constants.
EXPECTED = {
    "_Workspace_Handler_initialization": "1401e2f73551390ae6160d0c80d55663c87ef7c0bef33b91f90b9cd8ec19a26b",
    "_Thread_Handler_initialization": "add9de30a2ea2e707926682185908679288cbfadb2290aa7fa02d6342abd82ca",
}


def change(asm, start, end, replacement):
    if asm.count(start) != 1 or asm.count(end) != 1:
        raise ValueError("unexpected loop boundaries")
    return asm[: asm.index(start)] + replacement + asm[asm.index(end) :]


def specialize(name, asm):
    if name in EXPECTED and hashlib.sha256(asm.encode()).hexdigest() != EXPECTED[name]:
        raise ValueError(f"unreviewed loop assembly for {name}")
    if name == "_Workspace_Handler_initialization":
        # r4 is the validated word-aligned workspace. Drop trailing partial bytes.
        # Save the original size in r5 for the heap initializer.
        return change(
            asm,
            "L_Workspace_Handler_initialization_b4:",
            "L_Workspace_Handler_initialization_b9:",
            """shro 2,r5,g1
mov r4,g0
mov 0,g4
and 15,g0,g2
cmpobne 0,g2,Lws_words
cmpobg 16,g1,Lws_words
mov 0,g5
movl g4,g6
Lws_quad:
stq g4,(g0)
stq g4,16(g0)
stq g4,32(g0)
stq g4,48(g0)
lda 64(g0),g0
subo 16,g1,g1
cmpoble 16,g1,Lws_quad
Lws_words:
cmpobe 0,g1,L_Workspace_Handler_initialization_b9
Lws_one:
st g4,(g0)
addo 4,g0,g0
subo 1,g1,g1
cmpobne 0,g1,Lws_one
""",
        )
    if name == "_Thread_Handler_initialization":
        # The allocator returned 256 disjoint 16-byte chain headers. Keep
        # padding untouched even when a header lacks quadword alignment.
        return change(
            asm,
            "st g0,__Thread_Ready_chain\n",
            "L_Thread_Handler_initialization_b4:",
            """st g0,__Thread_Ready_chain
lda 4096(g0),g2
mov 0,g3
Lready:
addo 4,g0,g1
st g1,(g0)
st g3,4(g0)
st g0,8(g0)
addo 16,g0,g0
cmpobne g2,g0,Lready
""",
        )
    return asm
