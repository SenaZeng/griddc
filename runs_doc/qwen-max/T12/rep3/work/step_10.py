# Consolidated solve script kept for the record (same method as step files)
script = '''
import numpy as np, pandas as pd, pandapower as pp, networkx as nx, json
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
factors = pd.read_csv('load_profile.csv').sort_values('hour')['h'].to_numpy()
T = len(factors); P = 157.3; Cmax = 0.15*P; D = 6
total_cap = gens.p_max_mw.sum(); L0 = net.load.p_mw.sum()
cap_gen={}; cap_sgen={}
for _,r in gens.iterrows():
    k,i = r.gen_id.rsplit('_',1); i=int(i)
    if k=='gen': cap_gen[i]=r.p_max_mw
    elif k=='sgen': cap_sgen[i]=r.p_max_mw
dc = pp.create_load(net, bus=7, p_mw=0.0)
branches=[(k, int(i), n, e) for k,i,n,e in
          ((r.branch_id.rsplit('_',1)[0], r.branch_id.rsplit('_',1)[1], r.normal_mw, r.emergency_mw) for _,r in lim.iterrows())]

def set_state(fac,p):
    L=fac*L0+p
    for i in net.load.index:
        if i!=dc: net.load.at[i,'scaling']=fac
    net.load.at[dc,'p_mw']=p
    for i,c in cap_gen.items(): net.gen.at[i,'p_mw']=c/total_cap*L
    for i,c in cap_sgen.items(): net.sgen.at[i,'p_mw']=c/total_cap*L

def flows():
    return {(k,i): (net.res_line.at[i,'p_from_mw'] if k=='line' else net.res_trafo.at[i,'p_hv_mw']) for k,i,_,_ in branches}

def run(fac,p,out=None):
    if out:
        k,i=out
        (net.line if k=='line' else net.trafo).at[i,'in_service']=False
    set_state(fac,p); pp.rundcpp(net); f=flows()
    if out:
        k,i=out
        (net.line if k=='line' else net.trafo).at[i,'in_service']=True
    return f

def connected(out):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i in net.line.index:
        if net.line.at[i,'in_service'] and out!=('line',i):
            G.add_edge(net.line.at[i,'from_bus'],net.line.at[i,'to_bus'])
    for i in net.trafo.index:
        if net.trafo.at[i,'in_service'] and out!=('trafo',i):
            G.add_edge(net.trafo.at[i,'hv_bus'],net.trafo.at[i,'lv_bus'])
    return nx.is_connected(G)

# flows are affine: F = factor*A + p*B  (DC model, proportional dispatch)
topos=[(None, run(1,0), run(0,1))]
for k,i,_,_ in branches:
    if connected((k,i)):
        topos.append(((k,i), run(1,0,(k,i)), run(0,1,(k,i))))

lo=np.zeros(T); hi=np.full(T,np.inf)
for t in range(T):
    for out,A,B in topos:
        for k,i,n,e in branches:
            if out==(k,i): continue
            limit = n if out is None else e
            a=factors[t]*A[(k,i)]; b=B[(k,i)]
            if abs(b)<1e-12:
                if abs(a)>limit: lo[t]=1; hi[t]=-1
                continue
            p1=(-limit-a)/b; p2=(limit-a)/b
            lo[t]=max(lo[t],min(p1,p2)); hi[t]=min(hi[t],max(p1,p2))

# LP: min f  s.t. 0<=d_t<=fP, 0<=c_t<=0.15P, lo<=P-d+c<=hi,
# FIFO cumulative: C(t)<=D(t), D(t)<=C(min(t+6,T)), D(T)=C(T)
n=2*T+1; rows=[]; ub=[]
for t in range(T):
    r=lil_matrix((1,n)); r[0,t]=1; r[0,2*T]=-P; rows.append(r); ub.append(0.)
for t in range(T):
    r=lil_matrix((1,n)); r[0,t]=-1; r[0,T+t]=1; rows.append(r); ub.append(hi[t]-P)
for t in range(T):
    r=lil_matrix((1,n)); r[0,t]=1; r[0,T+t]=-1; rows.append(r); ub.append(P-lo[t])
for t in range(T):
    r=lil_matrix((1,n))
    for s in range(t+1): r[0,T+s]=1; r[0,s]=-1
    rows.append(r); ub.append(0.)
for t in range(T):
    r=lil_matrix((1,n)); te=min(t+D,T-1)
    for s in range(t+1): r[0,s]=1
    for s in range(te+1): r[0,T+s]=-1
    rows.append(r); ub.append(0.)
Aub=csr_matrix(np.vstack([r.toarray() for r in rows]))
Aeq=lil_matrix((1,n))
for s in range(T): Aeq[0,s]=1; Aeq[0,T+s]=-1
c=np.zeros(n); c[-1]=1
res=linprog(c,A_ub=Aub,b_ub=np.array(ub),A_eq=csr_matrix(Aeq),b_eq=[0],
            bounds=[(0,None)]*T+[(0,Cmax)]*T+[(0,1)],method='highs')
assert res.status==0
f=res.x[-1]
json.dump({'value': round(float(f),6)}, open('answer.json','w'))
print('minimum deferrable fraction =', f)
'''
open('solve.py','w').write(script)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True, timeout=550)
print(r.stdout, r.stderr)
print(open('answer.json').read())