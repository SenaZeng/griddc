import json, numpy as np, pandas as pd
with open('intervals.json') as f: data=json.load(f)
hours=np.array(data['hours']); intervals=data['intervals']
P=157.3
print('hours where P not feasible:', sum(1 for iv in intervals if iv is None or not (iv[0]<=P<=iv[1])))
for t,(h,iv) in enumerate(zip(hours,intervals)):
    if iv is None:
        print(t+1,h,'infeasible')
    elif not (iv[0]<=P<=iv[1]):
        print(t+1,h,'iv',iv,'P gap',iv[0]-P,iv[1]-P)
# min/max lb/ub
lbs=[iv[0] for iv in intervals if iv]
ubs=[iv[1] for iv in intervals if iv]
print('lb range', min(lbs), max(lbs))
print('ub range', min(ubs), max(ubs))
# print all with lb>0
print('positive lb hours:')
for t,iv in enumerate(intervals):
    if iv and iv[0]>1e-6:
        print(t+1, hours[t], iv)
print('min ub hours:')
for t,iv in enumerate(intervals):
    if iv and iv[1]<P:
        print(t+1, hours[t], iv, 'deficit', P-iv[1])