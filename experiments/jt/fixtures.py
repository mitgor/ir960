"""Small independent SSA probes for the JT mode."""

PACKED = """func __ftl_export.packed(i64, i32) -> i32 {
b0:
  %1:i64 = Arg #0
  %2:i32 = Arg #1
  %5:i32 = Shr %2, 2
  %6:i64 = ZExt %5
  %8:i64 = Shl %6, 2
  %9:i64 = Add %1, %8
  %10:i32 = Load.i32!t2 %9
  %12:i32 = And %2, 3
  %14:i32 = Shl %12, 3
  %15:i32 = Shr %10, %14
  %17:i32 = And %15, 255
  Ret %17
}
"""
BRANCH = """func __ftl_export.choose(i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = And %0, 4
  %2:i32 = Ne %1, 0
  CondBr %2, b2, b1
b1:
  Br b3
b2:
  Br b3
b3:
  %3:i32 = Phi [b1: 9], [b2: 12]
  Ret %3
}
"""
SELECT = """func __ftl_export.choose(i32, i32) -> i32 {
b0:
  %0:i32 = Arg #0
  %1:i32 = Arg #1
  %2:i32 = Slt %0, %1
  %3:i32 = Select %2, %0, %1
  Ret %3
}
"""
