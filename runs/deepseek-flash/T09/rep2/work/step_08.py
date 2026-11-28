import numpy as np, pandas as pd, json
A=np.load('A.npy'); net_=None
import pandapower as pp
net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv'); gen=pd.read_csv('generators.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus)
D1=net.load.p_mw.values.sum()
load0=np.zeros(nb)
for b,v in zip(net.load.bus, net.load.p_mw): load0[b]+=v
S=np.zeros(nb)
for b,v in zip(gen.bus, gen.p_max_mw): S[b]+=v
Stot=S.sum(); alpha=S/Stot
A1 = A@(alpha*D1 - load0)
B1 = A@(alpha - (np.arange(nb)==0))
L = lim.normal_mw.values
h = lp.h.values
print('A1 range', A1.min(), A1.max())
print('B1 range', B1.min(), B1.max())
has_b = np.abs(B1)>1e-9
print('branches with B1 zero:', np.where(~has_b)[0], [lim.branch_id[i] for i in np.where(~has_b)[0]])
# rigid: intersect intervals
lo=-1e18; hi=1e18; binding=None
for i in range(len(L)):
    if not has_b[i]:
        m=np.abs(h*A1[i]).max()
        if m>L[i]+1e-9: print('infeasible branch', lim.branch_id[i], m, L[i])
        continue
    for t in range(len(h)):
        a=h[t]*A1[i]; b=B1[i]
        # |a + P b| <= L
        if b>0:
            l1=(-L[i]-a)/b; u1=(L[i]-a)/b
        else:
            l1=(L[i]-a)/b; u1=(-L[i]-a)/b
        if l1>lo: lo=l1; binding=(lim.branch_id[i],t+1,'lower')
        if u1<hi: hi=u1; binding=(lim.branch_id[i],t+1,'upper')
print('rigid P interval', lo, hi, 'binding at hi', binding)
