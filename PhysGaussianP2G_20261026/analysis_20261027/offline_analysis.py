"""Analyze saved metrics and audit reduction membership using exact integers."""
from pathlib import Path
import json,math,random,struct,statistics
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
evidence=ROOT/'实测证据/campaign-v4b-20261026-evidence'
formal=json.loads((evidence/'campaign-v4b-20261026/analysis.json').read_text())
rng=random.Random(20261027);checked=0
for size in [1,2,4,8,16,32]:
    cases=[]
    for n in range(1,33):
        for pattern in ['same','alternating','ABA','mask','runs']:
            keys=[(0 if pattern=='same' else i%2 if pattern=='alternating' else [0,1,0][i%3] if pattern=='ABA' else i//3) if i<n and not(pattern=='mask' and i%3==0) else 2**31-1 for i in range(32)]
            cases.append((keys,n))
    for _ in range(2000):
        n=rng.randrange(1,33);cases.append(([rng.randrange(5) if i<n and rng.random()>.15 else 2**31-1 for i in range(32)],n))
    for keys,n in cases:
        # Independent oracle: directly scan contiguous equal-address runs inside
        # each group-sized bucket, then compare exact membership of leaders.
        expected={};i=0
        while i<32:
            end=i+1
            while end<32 and end%size and keys[end]==keys[i]:end+=1
            if keys[i]!=2**31-1:expected[i]=sum(1<<j for j in range(i,end))
            i=end
        heads=[i for i in range(32) if i%size==0 or (i>0 and keys[i]!=keys[i-1])]
        segments=[sum(h<=i for h in heads) for i in range(32)]
        values=[1<<i if keys[i]!=2**31-1 else 0 for i in range(32)]
        for offset in [16,8,4,2,1]:
            old=values.copy()
            for i in range(32):
                if i+offset<32 and segments[i]==segments[i+offset]:
                    assert not(old[i]&old[i+offset]),'duplicate contribution'
                    values[i]=old[i]|old[i+offset]
        actual={i:values[i] for i in heads if keys[i]!=2**31-1}
        assert actual==expected,(size,keys)
        checked+=1
def f32(x):return struct.unpack('f',struct.pack('f',x))[0]
def sequential(x):
    total=0.
    for v in x:total=f32(total+v)
    return total
def shuffle_tree(x):
    a=list(map(f32,x))
    for offset in [16,8,4,2,1]:
        old=a.copy()
        for i in range(len(a)):
            if i+offset<len(a):a[i]=f32(old[i]+old[i+offset])
    return a[0]
examples=[]
for values in [[1e8,-1e8,1,1,1,1,1,1],[1e8,1,1,1,-1e8,1,1,1]]:
    x=list(map(f32,values));examples.append({'input':x,'exact_sum_of_float32_inputs':math.fsum(x),
      'serial_fp32':sequential(x),'shuffle_style_fp32':shuffle_tree(x),
      'scope':'illustration only; GPU global atomic order is nondeterministic and not assumed serial'})
curves=[]
for v,q in formal['quality'].items():
    for row in q['stress_C_noninferiority']:
        curves.append({'variant':v,'frame':row['frame_one_based'],'field':row['field'],'excess_mean':row['mean'],'upper':row['upper'],'pass':row['pass']})
result={'status':'PASS_CPU_AUDIT','exact_membership_cases':checked,'group_sizes':[1,2,4,8,16,32],
 'claim_scope':'CPU semantic model of current-key segmentation and shuffle membership, not a GPU execution/compilation test',
 'numerical_examples':examples,'frozen_gate_curves':curves,'confirmed_facts':[
  'G1 and G2 first fail among stored checkpoints at frame32; crossing may occur between frames7 and32',
  'G1 also fails with sort every substep, so reusing sort order is not a necessary cause',
  'S1/C0 pass current long gates; grouped momentum path is the primary differential to investigate',
  'same single-step tolerance can hide sensitive low-mass-node velocity errors; raw per-node analysis remains needed'],
 'not_proven':['floating-point order is the sole cause','G1/G2 is less physically accurate than B0','FP64 local sums will restore the original trajectory']}
(HERE/'offline_analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps({'cases':checked,'examples':examples},indent=2))
