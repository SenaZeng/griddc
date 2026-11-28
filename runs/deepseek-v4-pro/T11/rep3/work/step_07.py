import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Ptot = gen_df.p_max_mw.sum()
base_load = net.load[['bus','p_mw']].copy()
total_bg = base_load.p_mw.sum()
print('Ptot', Ptot, 'total_bg', total_bg)

G = nx.MultiGraph()
G.add_nodes_from(range(net.bus.shape[0]))
for idx,row in net.line.iterrows():
    if row.in_service:
        G.add_edge(int(row.from_bus), int(row.to_bus), key=('line',idx))
for idx,row in net.trafo.iterrows():
    if row.in_service:
        G.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',idx))
print('connected base', nx.is_connected(G))
disconnect=[]
for u,v,k in G.edges(keys=True):
    H=G.copy()
    H.remove_edge(u,v,key=k)
    if not nx.is_connected(H):
        disconnect.append(k)
print('disconnecting branches count', len(disconnect))
print(disconnect)

def prep(net, h=1.0, q=0.0):
    n = copy.deepcopy(net)
    total = total_bg*h + q
    n.load.p_mw = base_load.p_mw.values * h
    for gidx in n.gen.index:
        pmax = n.gen.at[gidx,'max_p_mw']
        n.gen.at[gidx,'p_mw'] = total * pmax / Ptot
    for sidx in n.sgen.index:
        pmax = n.sgen.at[sidx,'max_p_mw']
        n.sgen.at[sidx,'p_mw'] = total * pmax / Ptot
    for eidx in n.ext_grid.index:
        n.ext_grid.at[eidx,'p_mw'] = total * n.ext_grid.at[eidx,'max_p_mw'] / Ptot
    if q != 0:
        pp.create_load(n, 6, p_mw=q, q_mvar=0, name='datacenter')
    return n, total

n,total = prep(net, 1.0, 0.0)
try:
    pp.rundcpp(n, check_connectivity=False, init='flat')
    print('base ok total', total)
    print('ext_grid res', n.res_ext_grid[['p_mw']].to_string())
    print('line flows head')
    print(n.res_line[['p_from_mw','p_to_mw']].head(10).to_string())
    print('trafo flows')
    print(n.res_trafo[['p_hv_mw','p_lv_mw']].to_string())
except Exception as e:
    import traceback; traceback.print_exc()
