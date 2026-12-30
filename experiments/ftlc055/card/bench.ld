ENTRY(_ram_payload_entry)
SECTIONS {
  . = origin;
  .text : {
    KEEP(*(.entry))
    . = ALIGN(0x4000);
    _ir_base = .; ir.o(.text*)
    . = ALIGN(0x4000);
    _gcc_base = .; o3u.o(.text*)
    *(.text*) *(.rodata*)
  }
  .data : { *(.data*) }
  .bss : { *(.bss*) *(COMMON) }
  .tail : { BYTE(0) . = ALIGN(4096); }
  ASSERT(. <= origin + 0x20000, "RAM1 test exceeds private 128 KiB")
}
