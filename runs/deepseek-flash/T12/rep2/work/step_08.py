import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx
net = pp.from_json('network.json')
nb = len(net.bus); nl=len(net.line); nt=len(net.trafo)
lim = pd.read_csv('limits.csv')

# working copy: neutralize specified injections
def prep(n):
    n.load['p_mw']=0.0
    n.sgen['p_mw']=0.0
    n.gen['p_mw']=0.0
    return n
net = prep(net)
base = net.deepcopy()
for b in range(nb):
    pp.create_sgen(base, b, p_mw=0.0, name=f"inj_{b}")
sgen_bus = np.array(base.sgen.bus.values)
inj_idx = {b: np.where(sgen_bus==b)[0] for b in range(nb)}

def flows(n, p):
    n = n.deepcopy()
    for i,b in enumerate(sgen_bus):
        n.sgen.at[n.sgen.index[i],'p_mw']=p[b]
    pp.rundcpp(n)
    lf = n.res_line.sort_index().p_from_mw.values
    tf = n.res_trafo.sort_index().p_hv_mw.values
    return np.concatenate([lf,tf])

p = np.zeros(nb); p[3]=1.0
f = flows(base,p)
print(f.round(4))
print('sum f', f.sum())
print(base.res_ext_grid.p_mw.values, base.res_ext_grid.p_mw.values.sum())
