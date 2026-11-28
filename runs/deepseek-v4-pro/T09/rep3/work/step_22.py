import pandapower as pp, numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from pandapower.pd2ppc import _pd2ppc
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import *

net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv').set_index('gen_id')
limits=pd.read_csv('limits.csv')
h=pd.read_csv('load_profile.csv')['h'].values.astype(float)
T=len(h); nb=len(net.bus); Gtot=gen_df.p_max_mw.sum()
load_by_bus=net.load.groupby('bus').p_mw.sum(); cap_by_bus=gen_df.groupby('bus').p_max_mw.sum()
L=np.zeros(nb); G=np.zeros(nb)
for b in range(nb): L[b]=load_by_bus.get(b,0.0); G[b]=cap_by_bus.get(b,0.0)
B0=L.sum()
# PTDF
pp.rundcpp(net, init='flat')
ppc=_pd2ppc(net)[0]
Bbus, Bf, Pbusinj, Pfinj, Cft = makeBdc(ppc['bus'], ppc['branch'])
Bbus_d=Bbus.toarray(); Bf_d=Bf.toarray()
slack=int(ppc['internal']['ac_slack_buses'][0])
non=[i for i in range(nb) if i!=slack]
PTDF=np.zeros((Bf_d.shape[0], nb))
PTDF[:,non]=Bf_d[:,non] @ np.linalg.inv(Bbus_d[np.ix_(non,non)])
delta0=np.zeros(nb); delta0[0]=1.0
A=PTDF @ (B0*G/Gtot - L)
B=PTDF @ (G/Gtot - delta0)
lim=limits.normal_mw.values
nvar=1+2*T
P_idx=0; d_start=1; r_start=1+T

rows=[]; cols=[]; vals=[]; b_ub=[]
counter=0
def add_row(coeffs, b):
    global counter
    for c,v in coeffs:
        if abs(v)>1e-15:
            rows.append(counter); cols.append(c); vals.append(v)
    b_ub.append(b)
    counter += 1

# line constraints
for t in range(T):
    ht=h[t]
    for j in range(len(lim)):
        add_row([(P_idx,B[j]), (d_start+t,-B[j]), (r_start+t,B[j])], lim[j]-ht*A[j])
        add_row([(P_idx,-B[j]), (d_start+t,B[j]), (r_start+t,-B[j])], lim[j]+ht*A[j])
# d <= 0.3P, r<=0.15P
for t in range(T):
    add_row([(P_idx,-0.3),(d_start+t,1.0)], 0.0)
    add_row([(P_idx,-0.15),(r_start+t,1.0)], 0.0)
# R<=C
for t in range(T):
    coeffs=[]
    for s in range(t+1):
        coeffs.append((r_start+s,1.0))
        coeffs.append((d_start+s,-1.0))
    add_row(coeffs, 0.0)
# C(t-6)<=R(t)
for k in range(6,T):
    coeffs=[]
    for s in range(0,k-6+1):
        coeffs.append((d_start+s,1.0))
    for s in range(0,k+1):
        coeffs.append((r_start+s,-1.0))
    add_row(coeffs, 0.0)
# gen capacity
for t in range(T):
    add_row([(P_idx,1.0),(d_start+t,-1.0),(r_start+t,1.0)], Gtot-h[t]*B0)

# final eq
A_eq = coo_matrix(([1.0]*T + [-1.0]*T, (np.zeros(2*T), np.r_[d_start+np.arange(T), r_start+np.arange(T)])), shape=(1,nvar)).tocsr()
b_eq=[0.0]

A_ub=coo_matrix((vals,(rows,cols)), shape=(counter,nvar)).tocsr()
b_ub=np.array(b_ub, dtype=float)
bounds=[(0,None)]*nvar
c=np.zeros(nvar); c[P_idx]=-1.0
print('A_ub shape', A_ub.shape, 'nnz', A_ub.nnz)
res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('success', res.success, 'message', res.message, 'status', res.status)
if res.success:
    print('P flex', -res.fun)
    P=res.x[P_idx]
    print('P',P)
    # report d/r extremes and constraints
    d=res.x[d_start:d_start+T]; r=res.x[r_start:r_start+T]
    print('d max', d.max(), 'r max', r.max())
    print('sum d', d.sum(), 'sum r', r.sum())
    # validate line constraints max margin
    margins=[]
    for t in range(T):
        x=P-d[t]+r[t]
        flows=h[t]*A+B*x
        marg=np.max(np.abs(flows)-lim)
        margins.append(marg)
    print('max line violation', max(margins))
    print('gen violations', max((h[t]*B0+P-d[t]+r[t]-Gtot) for t in range(T)))
    # backlog violations
    C=np.cumsum(d); R=np.cumsum(r)
    print('R<=C max', max(R-C))
    print('C(t-6)<=R max', max(np.maximum(0,np.concatenate([np.zeros(6), C[:-6]])-R)))
    np.save('flex_x.npy', res.x)
    np.savez('lp_data.npz', A=A,B=B,lim=lim,h=h)
else:
    print(res)
