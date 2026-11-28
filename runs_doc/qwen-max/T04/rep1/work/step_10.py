code = '''
# solve.py - T04 data center interconnection study (bus 1, class I, optimized dispatch, hour 1)
import pandapower as pp, numpy as np, pandas as pd, networkx as nx, json
from scipy.optimize import linprog
from scipy.sparse import csr_matrix

net = pp.from_json('network.json')
lim = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
h = float(pd.read_csv('load_profile.csv').query('hour==1').h.iloc[0])
nbus = len(net.bus); nb = len(lim); ng = len(gens)
branches = [(r.branch_id.split('_')[0], int(r.branch_id.split('_')[1])) for _,r in lim.iterrows()]

# bus loads (2.3)
d = np.zeros(nbus)
for _,r in net.load.iterrows(): d[int(r.bus)] += r.p_mw*h
Gmap = np.zeros((nbus,ng))
for j,(_,r) in enumerate(gens.iterrows()): Gmap[int(r.bus),j]=1
e1 = np.zeros(nbus); e1[1]=1

# sensitivity matrices via pandapower rundcpp (2.1)
n0 = pp.from_json('network.json'); n0.gen.p_mw=0; n0.sgen.p_mw=0; n0.load.p_mw=0
ts = pp.create_sgen(n0, bus=0, p_mw=0.0)
def flows(n):
    return np.array([n.res_line.p_from_mw.at[i] if t=='line' else n.res_trafo.p_hv_mw.at[i] for t,i in branches])
def build_A(excl=None):
    if excl:
        t,i=excl; (n0.line if t=='line' else n0.trafo).in_service.at[i]=False
    A=np.zeros((nb,nbus))
    for k in range(nbus):
        n0.sgen.at[ts,'bus']=k; n0.sgen.at[ts,'p_mw']=1.0
        pp.rundcpp(n0); A[:,k]=flows(n0)
    n0.sgen.at[ts,'p_mw']=0.0
    if excl:
        t,i=excl; (n0.line if t=='line' else n0.trafo).in_service.at[i]=True
    return A
def connected(excl):
    G=nx.Graph(); G.add_nodes_from(range(nbus))
    for k,(t,i) in enumerate(branches):
        if (t,i)==excl: continue
        G.add_edge(lim.from_bus[k], lim.to_bus[k])
    return nx.is_connected(G)

A0 = build_A()
conts = [(t,i,build_A((t,i))) for t,i in branches if connected((t,i))]  # 4.3

# LP: maximize Pdc (3.2 optimized dispatch, 2.4 bounds, 2.6 balance, 4.1/4.2 limits)
M = np.hstack([Gmap, -e1[:,None]])
normal = lim.normal_mw.values; emerg = lim.emergency_mw.values
rows=[A0@M, -(A0@M)]; rhs=[normal+A0@d, normal-A0@d]
for t,i,Ac in conts:
    keep=[k for k,(tt,ii) in enumerate(branches) if (tt,ii)!=(t,i)]
    Bc=Ac[keep]@M
    rows += [Bc,-Bc]; rhs += [emerg[keep]+Ac[keep]@d, emerg[keep]-Ac[keep]@d]
A_ub=csr_matrix(np.vstack(rows)); b_ub=np.concatenate(rhs)
A_eq=np.zeros((1,ng+1)); A_eq[0,:ng]=1; A_eq[0,ng]=-1
bounds=[(0,gens.p_max_mw[j]) for j in range(ng)]+[(0,None)]
c=np.zeros(ng+1); c[ng]=-1
res=linprog(c,A_ub=A_ub,b_ub=b_ub,A_eq=A_eq,b_eq=np.array([d.sum()]),bounds=bounds,method='highs')
assert res.success
value=float(res.x[ng]); disp={gens.gen_id[j]: float(res.x[j]) for j in range(ng)}

# verification with rundcpp: base + all non-islanding N-1 (4.1-4.3)
nv = pp.from_json('network.json'); nv.load.p_mw *= h
for gid,p in disp.items():
    if gid.startswith('gen_'): nv.gen.at[int(gid[4:]),'p_mw']=p
    elif gid.startswith('sgen_'): nv.sgen.at[int(gid[5:]),'p_mw']=p
    else: nv.ext_grid.at[int(gid.split('_')[-1]),'p_mw']=p
pp.create_load(nv, bus=1, p_mw=value)
pp.rundcpp(nv)
assert abs(nv.res_ext_grid.p_mw.at[0]-disp['ext_grid_0'])<1e-6
assert (np.abs(flows(nv))<=normal+1e-6).all()
for t,i,_ in conts:
    tab=nv.line if t=='line' else nv.trafo
    tab.in_service.at[i]=False; pp.rundcpp(nv); fc=flows(nv); tab.in_service.at[i]=True
    for k,(tt,ii) in enumerate(branches):
        if (tt,ii)!=(t,i): assert abs(fc[k])<=emerg[k]+1e-6, (t,i,branches[k])
print('verified. max data center power at bus 1 =', value, 'MW')
json.dump({'value': value, 'dispatch': disp}, open('answer.json','w'), indent=1)
'''
open('solve.py','w').write(code)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout, r.stderr)
print(open('answer.json').read())