import json
sol = json.load(open('sol.json'))
ans = {"value": round(sol['P_flex'], 6), "rigid_value": round(sol['P_rigid'], 6)}
json.dump(ans, open('answer.json','w'))
print(open('answer.json').read())

# consolidated solver script for the record
script = '''
import numpy as np, pandas as pd, json, pandapower as pp
from scipy.optimize import linprog

net = pp.from_json('network.json')
buses = sorted(net.bus.index.tolist()); nb=len(buses); bidx={b:i for i,b in enumerate(buses)}
limits = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
h = pd.read_csv('load_profile.csv').sort_values('hour').h.values; T=len(h)
lim = limits.normal_mw.values; K=len(limits)

load_b = np.zeros(nb)
for _,r in net.load.iterrows(): load_b[bidx[int(r.bus)]] += r.p_mw*r.scaling
G_b = np.zeros(nb)
for _,r in gens.iterrows(): G_b[bidx[int(r.bus)]] += r.p_max_mw
Ltot=load_b.sum(); Gtot=G_b.sum()

net.load.p_mw=0.0; net.gen.p_mw=0.0; net.sgen.p_mw=0.0
nload0=len(net.load)
def flows(p):
    net.load.p_mw=0.0
    for i,b in enumerate(buses):
        if abs(p[i])>0: pp.create_load(net,bus=b,p_mw=-p[i])
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    net.load=net.load.iloc[:nload0].copy()
    return f
M=np.zeros((K,nb))
for i,b in enumerate(buses):
    p=np.zeros(nb); p[i]=1; p[bidx[12]]-=1
    M[:,i]=flows(p)

alpha = M @ (G_b*Ltot/Gtot - load_b)
beta  = M @ (G_b/Gtot) - M[:,22]

# rigid
ub=np.inf
for k in range(K):
    for t in range(T):
        a=alpha[k]*h[t]; b=beta[k]
        if abs(b)<1e-12:
            assert abs(a)<=lim[k]+1e-9
        else:
            ub=min(ub,(lim[k]-a)/b if b>0 else (-lim[k]-a)/b)
P_rigid=ub

# flexible LP: x=[P,d(24),r(24)]
n=1+2*T; c=np.zeros(n); c[0]=-1
A=[]; bb=[]
def row(co,rhs):
    r=np.zeros(n)
    for i,v in co: r[i]+=v
    A.append(r); bb.append(rhs)
for k in range(K):
    for t in range(T):
        a=alpha[k]*h[t]; bt=beta[k]
        row([(0,bt),(1+t,-bt),(1+T+t,bt)], lim[k]-a)
        row([(0,-bt),(1+t,bt),(1+T+t,-bt)], lim[k]+a)
for t in range(T):
    row([(1+t,1),(0,-0.3)],0)
    row([(1+T+t,1),(0,-0.15)],0)
    row([(0,-1),(1+t,1),(1+T+t,-1)],0)
    row([(1+j,-1) for j in range(t+1)]+[(1+T+j,1) for j in range(t+1)],0)
    if t+1>4:
        row([(1+j,1) for j in range(t-3)]+[(1+T+j,-1) for j in range(t+1)],0)
Aeq=np.zeros((1,n))
for j in range(T): Aeq[0,1+j]=1; Aeq[0,1+T+j]=-1
res=linprog(c,A_ub=np.array(A),b_ub=np.array(bb),A_eq=Aeq,b_eq=[0],
            bounds=[(0,None)]*n,method='highs')
assert res.status==0
json.dump({"value":round(res.x[0],6),"rigid_value":round(P_rigid,6)},open('answer.json','w'))
print(res.x[0], P_rigid)
'''
open('solve.py','w').write(script)