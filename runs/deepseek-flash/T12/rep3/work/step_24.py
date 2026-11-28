import subprocess
code = r'''
import numpy as np, pandas as pd, pickle
d=pickle.load(open('setup.pkl','rb')); lim=d['lim']
h=pd.read_csv('load_profile.csv').h.values
Ltot=d['Ltot']; Gmax=d['Gmax']
T=len(h)
LO=np.zeros(T); HI=np.full(T,np.inf); LO_which=[None]*T; HI_which=[None]*T
for t in range(T):
    L=h[t]*Ltot
    lo=-np.inf; hi=np.inf; lw=hw=None
    for s in d['scen']:
        A,B,C=s['A'],s['B'],s['C']
        lims=np.array(lim[s['limitcol']],dtype=float)
        for k in range(len(A)):
            if s['out'] is not None:
                kk=s['out']
                # skip out branch row: correspond to branch index? branch rows ordered line then trafo, so row kk
                if k==kk: continue
            c=C[k]+L*A[k]
            b=B[k]
            if abs(b)<1e-12:
                if abs(c)>lims[k]+1e-9: 
                    hi=-np.inf; lo=np.inf
                continue
            if b>0:
                v1=(-lims[k]-c)/b; v2=(lims[k]-c)/b
            else:
                v1=(lims[k]-c)/b; v2=(-lims[k]-c)/b
            if v1>lo: lo=v1; lw=(s['id'],k)
            if v2<hi: hi=v2; hw=(s['id'],k)
    LO[t]=max(lo,0.0); HI[t]=min(hi, Gmax-L); LO_which[t]=lw; HI_which[t]=hw
print('T',T,'Ltot',Ltot)
print('h max',h.max(),'h min',h.min())
print('LO range',LO.min(),LO.max(),'HI range',HI.min(),HI.max())
print('P+0.15P',157.3*1.15,'P',157.3)
print('HImax>=180.895?',HI.max()>=180.895)
for t in range(0,168,12):
    print(t+1, round(h[t],4), round(LO[t],2), round(HI[t],2), LO_which[t], HI_which[t])
pickle.dump(dict(LO=LO,HI=HI),open('intervals.pkl','wb'))
'''
open('intervals.py','w').write(code)
r=subprocess.run(['python','intervals.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2000:])
