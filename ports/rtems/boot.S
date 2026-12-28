/* Emulator reset stub. Copy the linked image from the synthetic ROM into
   the bounded RTEMS profile's RAM, then publish its return and report. */
.text
.globl _start
_start:
    lda 0xc0004000,fp
    lda 64(fp),sp
    mov 0,g14
    lda 0xfef00000,g2
    lda 0xc0710000,g3
    ld 0xfeff1000,g4
copy:
    ld (g2),g5
    st g5,(g3)
    addo 4,g2,g2
    addo 4,g3,g3
    subo 4,g4,g4
    cmpobne 0,g4,copy
    lda 0xc000f800,g0
    lda 0x1960466,g1
    callx 0xc0710000
    st g0,0xc0001f00
    ldq 0xc000f800,r4
    ldq 0xc000f810,r8
    stq r4,0xc0001f10
    stq r8,0xc0001f20
.globl park
park:
    b park
