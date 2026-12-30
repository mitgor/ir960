.text
.globl _target
_target:
cmpobe 0,g0,Ldone
subo 1,g0,g0
bx _forward
Ldone:
ret
.globl _touch
_touch:
mov 13,g1
st g1,(g0)
mov 1,g0
ret
.data
.globl _shared
_shared:
.long 311
