import subprocess
code = r'''
import numpy as np, pandas as pd, pickle
d=pickle.load(open('setup.pkl','rb')); lim=d['lim']
print(lim['branch_id'][:12])
h=pd.read_csv('load_profile.csv').h.values
Ltot=d['Ltot']; Gmax=d['Gmax']; P=157.3
LO,HI=pickle.load(open('intervals.pkl','rb'))['LO'],pickle.load(open('intervals.pkl','rb'))['HI']
print('HI<P hours', (HI<P).sum())
print('deficit', np.maximum(P-HI,0).sum())
print('HI max', HI.max(), 'HI min', HI.min())
# which scenario drives HI
info=[]
for t in range(0,168):
    L=h[t]*Ltot
    best=(np.inf,None)
    for s in d['scen']:
        A,B,C=s['A'],s['B'],s['C']; lims=np.array(lim[s['limitcol']],dtype=float)
        for k in range(len(A)):
            if s['out'] is not None and k==s['out']: continue
            c=C[k]+L*A[k]; b=B[k]
            if abs(b)<1e-12: continue
            v1=(-lims[k]-c)/b; v2=(lims[k]-c)/b
            v=min(v1,v2)
            if v<best[0]: best=(v,(s['id'],k))
    info.append(best)
ids=set(b[1][0] for b in info)
print('scenarios limiting HI', ids)
for t in [0,6,30,40]:
    print(t+1, round(h[t],3), round(info[t][0],3), info[t][1])
'''
open('intervals2.py','w').write(code)
r=subprocess.run(['python','intervals2.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2000:])
