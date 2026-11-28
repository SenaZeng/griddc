import pandapower as pp, numpy as np, pandas as pd, networkx as nx
from scipy.optimize import linprog
import json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
h = 1.0
nbus = len(net.bus)
nb = len(limits)  # 37 branches: 33 lines + 5 trafos
nline = len(net.line)

def branch_flows(n):
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])

# base zero-injection flows and PTDF (slack = ext_grid bus 12)
n0 = pp.from_json('network.json')
n0.gen.p_mw = 0.0
n0.sgen.p_mw = 0.0
n0.load.p_mw = 0.0
F0 = branch_flows(n0)
print('F0 max abs', np.abs(F0).max())
PTDF = np.zeros((nb, nbus))
for b in range(nbus):
    n0.sgen.p_mw = 0.0
    if b not in n0.sgen.bus.values:
        pp.create_sgen(n0, bus=b, p_mw=0.0)
    idx = n0.sgen.index[n0.sgen.bus==b][0]
    n0.sgen.at[idx,'p_mw'] = 1.0
    PTDF[:,b] = branch_flows(n0) - F0
n0.sgen.p_mw = 0.0

# branch endpoints in order
fb = list(net.line.from_bus)+list(net.trafo.hv_bus)
tb = list(net.line.to_bus)+list(net.trafo.lv_bus)
fb = np.array(fb); tb=np.array(tb)

# connectivity for contingencies
G = nx.Graph()
G.add_nodes_from(range(nbus))
for k in range(nb):
    G.add_edge(int(fb[k]),int(tb[k]),key=k)
cont_ok = []
for k in range(nb):
    H = nx.Graph()
    H.add_nodes_from(range(nbus))
    for l in range(nb):
        if l!=k: H.add_edge(int(fb[l]),int(tb[l]))
    cont_ok.append(nx.is_connected(H))
print('skipped contingencies (islanding):', [limits.branch_id[k] for k in range(nb) if not cont_ok[k]])

# LODF
LODF = np.zeros((nb,nb))
for k in range(nb):
    if not cont_ok[k]: continue
    denom = 1 - (PTDF[k,fb[k]]-PTDF[k,tb[k]])
    for l in range(nb):
        if l==k: continue
        LODF[l,k] = (PTDF[l,fb[k]]-PTDF[l,tb[k]])/denom

# generator bus mapping
gbus = gens.bus.values
pmax = gens.p_max_mw.values
ng = len(gens)
Gm = np.zeros((nbus,ng))
for i,b in enumerate(gbus): Gm[b,i]=1.0

d = np.zeros(nbus)
for _,row in net.load.iterrows():
    d[int(row.bus)] += row.p_mw*h
Dtot = d.sum()
Pg = PTDF@Gm         # nb x ng
pd_ = PTDF@d
p1 = PTDF[:,1]       # data center at bus 1

normal = limits.normal_mw.values
emerg = limits.emergency_mw.values

A=[]; bb=[]
# base
A.append(np.hstack([Pg, -p1[:,None]])); bb.append(normal - F0 + pd_)
A.append(np.hstack([-Pg, p1[:,None]])); bb.append(normal + F0 - pd_)
# contingencies
for k in range(nb):
    if not cont_ok[k]: continue
    M = PTDF + LODF[:,k][:,None]*PTDF[k,:][None,:]   # nb x nbus
    c0 = F0 + LODF[:,k]*F0[k]
    Mg = M@Gm; Md = M@d; Mp = M[:,1]
    keep = [l for l in range(nb) if l!=k]
    A.append(np.hstack([Mg[keep], -Mp[keep,None]])); bb.append(emerg[keep]-c0[keep]+Md[keep])
    A.append(np.hstack([-Mg[keep], Mp[keep,None]])); bb.append(emerg[keep]+c0[keep]-Md[keep])

A=np.vstack(A); bb=np.concatenate(bb)
Aeq = np.zeros((1,ng+1)); Aeq[0,:ng]=1; Aeq[0,ng]=-1
beq=[Dtot]
c = np.zeros(ng+1); c[ng]=-1
bounds = [(0,p) for p in pmax]+[(0,None)]
res = linprog(c, A_ub=A, b_ub=bb, A_eq=Aeq, b_eq=beq, bounds=bounds, method='highs')
print(res.status, res.message)
P = res.x[ng]
g = res.x[:ng]
print('P max =', P)
print('sum g', g.sum(), 'load+P', Dtot+P)
dispatch = {gens.gen_id[i]: float(g[i]) for i in range(ng)}
print(dispatch)
np.save('PTDF.npy', PTDF); np.save('F0.npy', F0)
json.dump({'P':float(P),'dispatch':dispatch}, open('lp_result.json','w'), indent=1)