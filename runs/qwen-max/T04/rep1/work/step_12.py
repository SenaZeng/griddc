import numpy as np, pandas as pd, json
import pandapower as pp

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
x = np.load('sol.npy'); g = x[:-1]; d = x[-1]
nbrc = len(lim)

def build_net(d, g):
    net = pp.from_json('network.json')
    # map dispatch by id
    gmap = dict(zip(gens.gen_id, g))
    net.gen.p_mw = [gmap[f'gen_{i}'] for i in net.gen.index]
    net.sgen.p_mw = [gmap[f'sgen_{i}'] for i in net.sgen.index]
    # ext_grid is slack; its injection determined by balance
    pp.create_load(net, bus=1, p_mw=d, q_mvar=0.0)
    return net

def flows(net):
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

net = build_net(d, g)
pp.rundcpp(net)
print('ext_grid p (should be 197):', net.res_ext_grid.p_mw.values)
f = flows(net)
viol = np.abs(f) - lim.normal_mw.values
print('base max violation:', viol.max(), 'at', lim.branch_id[viol.argmax()])

fbus = np.load('fbus.npy'); tbus = np.load('tbus.npy')
import networkx as nx
worst = -1e9; worstk=None; worstl=None
for k in range(nbrc):
    Gk = nx.Graph(); Gk.add_nodes_from(range(len(net0.bus)))
    for j in range(nbrc):
        if j!=k: Gk.add_edge(int(fbus[j]), int(tbus[j]))
    if not nx.is_connected(Gk): continue
    net = build_net(d, g)
    if k < len(net.line): net.line.at[k,'in_service']=False
    else: net.trafo.at[k-len(net.line),'in_service']=False
    pp.rundcpp(net)
    f = flows(net)
    for l in range(nbrc):
        if l==k: continue
        v = abs(f[l]) - lim.emergency_mw[l]
        if v > worst: worst=v; worstk=lim.branch_id[k]; worstl=lim.branch_id[l]
print('worst N-1 violation:', worst, worstk, worstl)
print('balance check: sum g + ? ; sum g =', g.sum(), 'load+d =', net0.load.p_mw.sum()+d)
print('gen bounds ok:', np.all(g>=-1e-9) and np.all(g<=gens.p_max_mw.values+1e-9))