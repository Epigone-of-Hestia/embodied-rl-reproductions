"""Assemble a sequential, non-FMA FP32 P2G program. Addresses and operations are explicit."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
code=[]; listing=[]
OPS={'END':0,'ADD':1,'SUB':2,'MUL':3,'F2I':4,'I2F':5,'CHECK':6,'EMIT':7,'PIC':8}
def op(name,d=0,a=0,b=0,imm=0):
    code.append((OPS[name]<<28)|(d<<21)|(a<<14)|(b<<7)|imm)
    listing.append(f'{len(code)-1:04d}: {name:5s} r{d:<3} r{a:<3} r{b:<3} {imm}')
# r0..25: x3,v3,C9,tau9,m,V. r26 h; r27 1/h; r28 dt; r29 rpic_damping.
# r32..34 integer base, r35..37 fx. r40..48 weights, r49..57 derivatives.
# r64..72 damped C, r73..75 dpos, r76..78 grad(w), r79 weight, r80..83 packet.
# r104=0,r105=.5,r106=1,r107=1.5,r108=.75,r109=-2,r110=2.
for axis in range(3):
    op('MUL',96,axis,27);op('SUB',97,96,105);op('F2I',32+axis,97)
    op('I2F',98,32+axis);op('SUB',35+axis,96,98)
op('CHECK')
for axis in range(3):
    fx=35+axis; w=40+3*axis; dw=49+3*axis
    op('SUB',96,107,fx);op('MUL',97,96,96);op('MUL',w,97,105)
    op('SUB',96,fx,106);op('MUL',97,96,96);op('SUB',w+1,108,97)
    op('SUB',96,fx,105);op('MUL',97,96,96);op('MUL',w+2,97,105)
    op('SUB',dw,fx,107);op('SUB',96,fx,106);op('MUL',dw+1,109,96)
    op('SUB',dw+2,fx,105)
# Damping exactly as SPEC/official formula, but separate rounded operations (no FMA).
op('SUB',96,106,29);op('MUL',97,29,105)
for row in range(3):
    for col in range(3):
        c=6+3*row+col;ct=6+3*col+row;dst=64+3*row+col
        op('MUL',98,96,c);op('SUB',99,c,ct);op('MUL',99,97,99)
        op('ADD',dst,98,99);op('PIC',dst,dst)
# P1: a particle's V and tau do not change across its 27 neighbors.
# Compute the SAME rounded MUL then zero-minus once, preserving all later dot/add order.
scaled_regs=[58,59,60,61,62,63,84,85,86]
for j,dst in enumerate(scaled_regs):
    op('MUL',dst,25,15+j);op('SUB',dst,104,dst)
# P2: dpos[a] depends on only one of i/j/k. Cache each rounded C[r,a]*dpos[a,k].
# Keep the dot-product ADD tree unchanged; no particles or summation terms are merged.
cprod_regs=[30,31,38,39,73,74,75,87,88,89,90,91,92,93,94,95,102,103,111,112,113,114,115,116,117,118,119]
for axis in range(3):
    for k in range(3):
        op('SUB',96,[104,106,110][k],35+axis);op('MUL',96,96,26)
        for row in range(3):
            op('MUL',cprod_regs[row*9+axis*3+k],64+3*row+axis,96)
# Ceff is no longer needed after cprod is prepared: reuse its 9 registers for w0*w1.
for i in range(3):
    for j in range(3):op('MUL',64+3*i+j,40+i,43+j)
for index in range(27):
    ijk=[index//9,(index//3)%3,index%3]
    ws=[40+3*a+ijk[a] for a in range(3)]
    ds=[49+3*a+ijk[a] for a in range(3)]
    op('MUL',79,64+3*ijk[0]+ijk[1],ws[2])
    for a in range(3):
        factors=ws.copy();factors[a]=ds[a]
        if a==2:op('MUL',96,64+3*ijk[0]+ijk[1],factors[2])
        else:
            op('MUL',96,factors[0],factors[1]);op('MUL',96,96,factors[2])
        op('MUL',76+a,96,27)
    op('MUL',80,79,24)
    for row in range(3):
        # tau is scaled per element BEFORE dot product, matching source (-V*tau)*grad.
        op('ADD',96,cprod_regs[row*9+ijk[0]],cprod_regs[row*9+3+ijk[1]])
        op('ADD',96,96,cprod_regs[row*9+6+ijk[2]])
        op('ADD',96,3+row,96);op('MUL',100,80,96)
        for col in range(3):
            op('MUL',96,scaled_regs[3*row+col],76+col)
            if col==0: op('ADD',101,104,96)
            else: op('ADD',101,101,96)
        op('MUL',101,28,101);op('ADD',81+row,100,101)
    op('EMIT',imm=index)
op('END')
assert len(code)<4096
(ROOT/'rtl/program.hex').write_text(''.join(f'{v:08x}\n' for v in code)+''.join('00000000\n' for _ in range(4096-len(code))))
(ROOT/'results/program_listing.txt').write_text('\n'.join(listing)+'\n')
(ROOT/'results/program_info.json').write_text(json.dumps(dict(variant='P2_separable_product_reuse',instructions=len(code),baseline_instructions=2317,p1_instructions=1849,saved_instructions_per_particle=2317-len(code),coefficient_registers=scaled_regs,cprod_registers=cprod_regs,cache_words=45,cache_payload_bits=1440,rom_words=4096,fp32=True,fma=False,preserves_addition_tree=True),indent=2))
print('ASSEMBLED',len(code),'instructions')
