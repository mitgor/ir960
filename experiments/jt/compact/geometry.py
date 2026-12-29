"""Private, linked fixed-point and visplane specializations."""


def distance():
    # The angle index is floor(min/max * 2048). The quotient cannot
    # overflow for nonnegative deltas. Preserve the signed helper for
    # INT_MIN, which remains negative under two's complement abs.
    return """
.align 4
.globl _R_PointToDist
_R_PointToDist:
ld _viewx,g2
subo g2,g0,g0
bbc 31,g0,Ldist_x
subo g0,0,g0
Ldist_x:
ld _viewy,g2
subo g2,g1,g1
bbc 31,g1,Ldist_y
subo g1,0,g1
Ldist_y:
cmpible g0,g1,Ldist_sorted
mov g1,r4
mov g0,g1
mov r4,g0
Ldist_sorted:
cmpobe 0,g1,Ldist_zero
bbs 31,g0,Ldist_signed
shlo 11,g0,r4
shro 21,g0,r5
ediv g1,r4,r6
ld _tantoangle[r7*4],g2
lda 1073741824(g2),g2
shro 19,g2,g2
ld _finesine[g2*4],g2
shro 14,g1,g3
cmpobge g3,g2,Ldist_max
shlo 16,g1,r4
shro 16,g1,r5
ediv g2,r4,r6
mov r7,g0
ret
Ldist_max:
ldconst 2147483647,g0
ret
Ldist_zero:
mov 0,g0
ret
Ldist_signed:
mov g1,r4
callx _FixedDiv
shri 5,g0,g0
ld _tantoangle[g0*4],g0
lda 1073741824(g0),g0
shro 19,g0,g0
ld _finesine[g0*4],g1
mov r4,g0
bx _FixedDiv
"""


def visplanes():
    # 664-byte records start on 8-byte boundaries. Clear exactly the
    # 320-byte top field at offset 21 without touching the sentinels.
    return """
.text
.align 4
.globl _R_FindPlane
_R_FindPlane:
ld _skyflatnum,g3
cmpobne g3,g1,Lfind_normal
mov 0,g0
mov 0,g2
Lfind_normal:
ld _lastvisplane,r4
lda _visplanes,r5
cmpobe r4,r5,Lfind_new
Lfind_loop:
ld (r5),g3
cmpobe g0,g3,Lfind_height
Lfind_next:
lda 664(r5),r5
cmpobl r5,r4,Lfind_loop
Lfind_new:
lda _visplanes+84992,g3
cmpobe r4,g3,Lfind_error
stl g0,(r4)
st g2,8(r4)
ldconst 320,g1
ldconst 0xffffffff,g2
b Lplane_create
Lfind_height:
ld 4(r5),g3
cmpobne g1,g3,Lfind_next
ld 8(r5),g3
cmpobne g2,g3,Lfind_next
mov r5,g0
ret
Lfind_error:
lda Lfind_message,g0
callx _I_Error
ret
Lfind_message:
.ascii "R_FindPlane: no more visplanes\\0"
.align 4
.globl _R_CheckPlane
_R_CheckPlane:
ld 12(g0),g3
ld 16(g0),g4
cmpibg g1,g4,Lplane_right
cmpibl g2,g3,Lplane_left
mov g1,g5
cmpibge g1,g3,Lplane_start
mov g3,g5
mov g1,g3
Lplane_start:
mov g2,g6
cmpible g2,g4,Lplane_end
mov g4,g6
mov g2,g4
Lplane_end:
ldconst 255,g7
Lplane_check_top:
ldob 21(g0)[g5*1],r4
cmpobne r4,g7,Lplane_split
addo 1,g5,g5
cmpible g5,g6,Lplane_check_top
st g3,12(g0)
st g4,16(g0)
ret
Lplane_right:
cmpibge g1,g3,Lplane_right_end
st g1,12(g0)
Lplane_right_end:
st g2,16(g0)
ret
Lplane_left:
st g1,12(g0)
ret
Lplane_split:
ld _lastvisplane,r4
ldl (g0),r6
ld 8(g0),g3
stl r6,(r4)
st g3,8(r4)
Lplane_create:
mov r4,g0
lda 664(r4),r4
st r4,_lastvisplane
st g1,12(g0)
st g2,16(g0)
ldconst 0xffffffff,r4
mov r4,r5
stob r4,21(g0)
stos r4,22(g0)
lda 24(g0),g3
lda 312(g0),g4
Lplane_clear:
stl r4,(g3)
stl r4,8(g3)
stl r4,16(g3)
stl r4,24(g3)
lda 32(g3),g3
cmpobl g3,g4,Lplane_clear
stl r4,312(g0)
stl r4,320(g0)
stl r4,328(g0)
st r4,336(g0)
stob r4,340(g0)
ret
"""
