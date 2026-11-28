import pandapower as pp, numpy as np, pandas as pd, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, vstack, hstack, coo_matrix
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

# Build constraints with scipy sparse coo rows.
rows=[]; cols=[]; vals=[]; b_ub=[]; row_counter=0

def add_row(coeffs, b):
    nonlocal row_counter
    # coeffs list of (col, val)
    for c,v in coeffs:
        if abs(v)>1e-15:
            rows.append(row_counter); cols.append(c); vals.append(v)
    b_ub.append(b)
    row_counter += 1

# line constraints: for each t, branch
for t in range(T):
    ht=h[t]
    for j in range(len(lim)):
        # B*P - B*d_t + B*r_t <= lim - ht*A
        # -B*P + B*d_t - B*r_t <= lim + ht*A
        add_row([(P_idx,B[j]), (d_start+t,-B[j]), (r_start+t,B[j])], lim[j]-ht*A[j])
        add_row([(P_idx,-B[j]), (d_start+t,B[j]), (r_start+t,-B[j])], lim[j]+ht*A[j])

# d <= 0.3P, r<=0.15P
for t in range(T):
    add_row([(P_idx,-0.3),(d_start+t,1.0)], 0.0)
    add_row([(P_idx,-0.15),(r_start+t,1.0)], 0.0)

# R(t) <= C(t) for all t
for t in range(T):
    coeffs=[]
    for s in range(t+1):
        coeffs.append((r_start+s,1.0))
        coeffs.append((d_start+s,-1.0))
    add_row(coeffs, 0.0)

# C(t-6) <= R(t) for t=7..T (0-index k=6..T-1)
for k in range(6,T):
    coeffs=[]
    for s in range(0,k-6+1):  # s=0..k-6
        coeffs.append((d_start+s,1.0))
    for s in range(0,k+1):
        coeffs.append((r_start+s,-1.0))
    add_row(coeffs, 0.0)

# generation capacity total <= Gtot
for t in range(T):
    add_row([(P_idx,1.0),(d_start+t,-1.0),(r_start+t,1.0)], Gtot-h[t]*B0)

# final equality sum(d-r)=0
A_eq_coo = coo_matrix(([1.0]*T + [-1.0]*T, (np.arange(2*T), np.r_[d_start+np.arange(T), r_start+np.arange(T)])), shape=(1,nvar))
b_eq=[0.0]

# Build sparse matrix
A_ub=coo_matrix((vals,(rows,cols)), shape=(row_counter,nvar)).tocsr()
b_ub=np.array(b_ub, dtype=float)

# bounds: P>=0, d,r>=0 (no upper finite; constraints handle)
bounds=[(0,None)]*nvar
c=np.zeros(nvar); c[P_idx]=-1.0
print('A_ub shape', A_ub.shape, 'nnz', A_ub.nnz)
res=linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq_coo.tocsr(), b_eq=b_eq, bounds=bounds, method='highs')
print(res.success, res.message)
print('status', res.status)
print('P', -res.fun if res.success else None)
print('x shape', res.x.shape if res.x is not None else None)
# save maybe
np.save('flex_x.npy', res.x if res.x is not None else np.array([]))
print(res)
