"""Remove unused i960 inline assembly definitions only in the FTLC input."""

import re
from pathlib import Path
import sys

units = {
    "wkspace": [
        "_Workspace_Handler_initialization",
        "_Workspace_Allocate_or_fatal_error",
    ],
    "thread": ["_Thread_Handler_initialization"],
    "heapallocate": ["_Heap_Allocate"],
    "threadsetpriority": ["_Thread_Set_priority"],
    "threadstart": ["_Thread_Start"],
    "threadq": ["_Thread_queue_Initialize"],
    "heap": ["_Heap_Initialize"],
    "watchdog": ["_Watchdog_Handler_initialization"],
    "object": ["_Objects_Handler_initialization"],
}


def prepare(text):
    for name in (
        "i960_get_fp",
        "CPU_swap_u32",
        "_Thread_Disable_dispatch",
        "_Thread_Unnest_dispatch",
        "_Priority_Get_highest",
    ):
        text = re.sub(
            r"^static (?:inline|__inline__) ([^\n]*?\b"
            + name
            + r"\([^;{}]*\))\s*\{.*?^\}",
            r"extern \1;",
            text,
            flags=re.M | re.S,
        )
    if "asm volatile" in text:
        raise ValueError("unexpected inline assembly")
    # Make the ILP32 size_t conversions explicit before FTLC folds constants.
    text = text.replace("(-1 - (sizeof( void * ) * 2))", "0xfffffff7u")
    text = text.replace("size / sizeof( unsigned32 )", "size / 4u")
    return "extern void *memset(void *, int, unsigned int);\n" + text


if __name__ == "__main__":
    path = Path(sys.argv[1])
    for unit in units:
        (path / (unit + ".c")).write_text(prepare((path / (unit + ".i")).read_text()))
