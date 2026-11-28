import numpy as np, pandas as pd, pickle, pandapower as pp, networkx as nx, json, copy
from scipy.optimize import linprog
net = pp.from_json('network.json')
NB=24; NL=len(net.line); NT=len(net.trafo); NBR=NL+NT
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
As=pickle.load(open('As.pkl','rb'))
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
NG=len(gens)
norm=limits.normal_mw.values; emer=limits.emergency_mw.values
Cg=np.zeros((NB,NG))
for j,r in gens.iterrows(): Cg[r.bus,j]=1.0
Lbus=np.bincount(net.load.bus.values, weights=net.load.p_mw.values, minlength=NB)
e1=np.zeros(NB); e1[1]=1.0
n=NG+1

def solve(margin, extra_eq=None):
    A_ub=[]; b_ub=[]
    def add_case(M, lims, mask=None):
        lims=np.array(lims)-margin
        Ac=M@Cg; Al=M@Lbus; Ad=M@e1
        for k in range(M.shape[0]):
            if mask is not None and not mask[k]: continue
            row=np.zeros(n); row[:NG]=Ac[k]; row[NG]=-Ad[k]
            A_ub.append(row); b_ub.append(lims[k]+Al[k])
            A_ub.append(-row); b_ub.append(lims[k]-Al[k])
    add_case(As['base'], norm)
    for br in branches:
        if br==('line',9): continue   # islanding case, excluded
        mask=np.ones(NBR,bool); mask[branches.index(br)]=False
        add_case(As[br], emer, mask)
    A_eq=np.zeros((1,n)); A_eq[0,:NG]=1; A_eq[0,NG]=-1
    b_eq=np.array([Lbus.sum()])
    bounds=[(0,r.p_max_mw) for _,r in gens.iterrows()]+[(0,None)]
    c=np.zeros(n); c[NG]=-1
    res=linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
    return res

for m in [0.0, 0.01, 0.1]:
    r=solve(m); print('margin',m,'status',r.status,'dc',r.x[NG])
r=solve(0.1); x=r.x
np.save('x3.npy',x)
print(json.dumps({gid: round(float(v),4) for gid,v in zip(gens.gen_id, x[:NG])}, indent=0))
print('dc', x[NG])
