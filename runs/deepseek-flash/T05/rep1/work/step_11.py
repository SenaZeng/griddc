import pickle, numpy as np
cons = pickle.load(open('cons.pkl','rb'))
Dmax = 106.80738385818324
rows=[]
for (name,ko,c0,c1,lim) in cons:
    f = c0 + c1*Dmax
    rows.append((abs(f)/lim, name, ko, f, lim))
rows.sort(reverse=True)
for r in rows[:20]:
    print(f"{r[0]*100:7.3f}%  {r[1]:8s} outage={str(r[2]):8s} f={r[3]:9.3f} lim={r[4]:8.3f}")
print('---')
# all >=99.9%
sel=[r for r in rows if r[0]>=0.999-1e-12]
print(len(sel))
for r in sel: print(r)
# base case (normal state only) max loading
print('--- base case D=0 normal loadings ---')
import pandas as pd
lim = pd.read_csv('limits.csv').set_index('branch_id')
for (name,ko,c0,c1,l) in cons:
    if ko is None:
        print(f"{name:8s} {abs(c0)/l*100:7.2f}%  f0={c0:9.3f} lim={l}")
