import numpy as np, pandas as pd, pickle, networkx as nx, pandapower as pp
from scipy.optimize import linprog
net = pp.from_json('network.json')
NB=24; NL=len(net.line); NT=len(net.trafo); NBR=NL+NT
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
As=pickle.load(open('As.pkl','rb'))
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
NG=len(gens)
sel=[]; lo=[]; hi=[]
for j,r in limits.iterrows():
    if r.branch_id.startswith('line'): sel.append(('line',int(r.branch_id.split('_')[1])))
    else: sel.append(('trafo',int(r.branch_id.split('_')[1])))
order=[(k,i) for k,i in sel]
assert order==branches, (order[:3],branches[:3])
norm=limits.normal_mw.values; emer=limits.emergency_mw.values

Cg=np.zeros((NB,NG))
for j,r in gens.iterrows(): Cg[r.bus,j]=1.0
Lbus=np.bincount(net.load.bus.values, weights=net.load.p_mw.values, minlength=NB)
e1=np.zeros(NB); e1[1]=1.0

def P_of(x):
    return Cg@x[:NG] - Lbus - x[NG]*e1

# variables: NG gens + dc
n=NG+1
A_ub=[]; b_ub=[]
def add_case(Amat, lims, keep_mask=None):
    # |A P| <= lim
    M = Amat  # (NBR,NB)
    # P = Cg p - L - dc e1 -> A P = A Cg p - A L - dc A e1
    Ac = M@Cg   # (NBR,NG)
    Al = M@Lbus
    Ad = M@e1
    for k in range(M.shape[0]):
        if keep_mask is not None and not keep_mask[k]: continue
        row=np.zeros(n); row[:NG]=Ac[k]; row[NG]=-Ad[k]
        A_ub.append(row); b_ub.append(lims[k]+Al[k])
        A_ub.append(-row); b_ub.append(lims[k]-Al[k])

add_case(As['base'], norm)
for br in branches:
    A=As[br]
    mask=np.ones(NBR,bool); mask[branches.index(br)]=False
    # skip if disconnected
    add_case(A, emer, mask)

A_ub=np.array(A_ub); b_ub=np.array(b_ub)
bounds=[(0,r.p_max_mw) for _,r in gens.iterrows()]+[(0,None)]
c=np.zeros(n); c[NG]=-1
res=linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method='highs')
print(res.status, res.message, -res.fun)
x=res.x
print('dc',x[NG])
disp={r.gen_id:x[j] for j,r in gens.iterrows()}
for k,v in disp.items(): print(k, round(v,3))
np.save('x.npy',x)
