import pandapower as pp, numpy as np, pandas as pd, json
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import *
from pandapower.pypower.idx_brch import *

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
limits=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
T=len(h)
Gtot=gen_df.p_max_mw.sum()
# background load by bus
load_by_bus=net.load.groupby('bus').p_mw.sum()
cap_by_bus=gen_df.groupby('bus').p_max_mw.sum()
nb=len(net.bus)
L=np.zeros(nb); G=np.zeros(nb)
for b in range(nb):
    L[b]=load_by_bus.get(b,0.0)
    G[b]=cap_by_bus.get(b,0.0)
B0=L.sum()

# build PTDF
pp.rundcpp(net, init='flat')  # needed for ppc? maybe not but ok
ppc=_pd2ppc(net)[0]
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(ppc['bus'], ppc['branch'])
Bbus_d=Bbus.toarray(); Bf_d=Bf.toarray()
# slack bus from internal
slack=int(ppc['internal']['ac_slack_buses'][0])
non=[i for i in range(nb) if i!=slack]
PTDF=np.zeros((Bf_d.shape[0], nb))
PTDF[:,non]=Bf_d[:,non] @ np.linalg.inv(Bbus_d[np.ix_(non,non)])
# compute A and B per branch
delta0=np.zeros(nb); delta0[0]=1.0
A=PTDF @ (B0*G/Gtot - L)
B=PTDF @ (G/Gtot - delta0)
print('A')
print(np.round(A,3))
print('B')
print(np.round(B,3))
print('limits')
print(limits.normal_mw.values)
# check sum A,B (should zero?)
print('sum A', A.sum(), 'sum B', B.sum())

# rigid max
lim=limits.normal_mw.values
Pmax=np.inf
binding=None
for t in range(T):
    for j in range(len(lim)):
        # constraint A_j*h + B_j*P <= lim_j and >= -lim_j
        if abs(B[j])<1e-12:
            if abs(h[t]*A[j]) > lim[j]+1e-9:
                print('infeasible at zero', t,j,h[t]*A[j],lim[j])
                Pmax=0
                break
            continue
        # B*P <= lim - h*A
        if B[j]>0:
            ub=(lim[j]-h[t]*A[j])/B[j]
        else:
            ub=(-lim[j]-h[t]*A[j])/B[j]
        # B*P >= -lim - h*A -> if B>0: P >= (-lim-h*A)/B ; if B<0: P <=? Let's derive robust.
        # lower bound for P from B*P >= low
        low=-lim[j]-h[t]*A[j]
        high=lim[j]-h[t]*A[j]
        if B[j]>0:
            cand_high=high/B[j]
            # low <= B*P automatically? Need P >= low/B, but low could be neg, P>=0 may satisfy; include to ensure.
            cand_low=low/B[j]
        else:
            cand_high=low/B[j]  # because dividing flips
            cand_low=high/B[j]
        if cand_high < -1e-9:
            Pmax=min(Pmax, -1) # impossible? Actually cand_high may be positive or negative
        # Actually P>=0 and need P <= cand_high? Wait if B>0, high>=B*P => P<=high/B; low<=B*P => P>=low/B (lower bound). But lower bound may be negative; if positive may restrict.
        # The maximum P constrained by upper bounds. We can simply for rigid compute feasible interval intersection over all constraints.
# better do interval intersection
P_lo=0.0; P_hi=np.inf
for t in range(T):
    for j in range(len(lim)):
        aj=h[t]*A[j]
        # -lim <= aj + B*P <= lim
        lo=-lim[j]-aj
        hi=lim[j]-aj
        if abs(B[j])<1e-12:
            if lo>1e-9 or hi<-1e-9:
                P_hi=-1
        else:
            if B[j]>0:
                c_lo=lo/B[j]
                c_hi=hi/B[j]
            else:
                c_lo=hi/B[j]
                c_hi=lo/B[j]
            P_lo=max(P_lo,c_lo)
            P_hi=min(P_hi,c_hi)
print('rigid interval', P_lo, P_hi)
# also generation capacity P <= min((Gtot-hB0)/1)
gen_P=min((Gtot-h[t]*B0) for t in range(T))
print('gen P limit', gen_P)
rigid=min(P_hi, gen_P) if P_lo <= P_hi else 0
print('rigid max', rigid)
# identify binding constraints near P_hi
if np.isfinite(P_hi):
    margin=[]
    for t in range(T):
        for j in range(len(lim)):
            val=abs(h[t]*A[j]+P_hi*B[j])-lim[j]
            margin.append((val,t,j))
    margin.sort(reverse=True)
    print('top margins', margin[:10])
