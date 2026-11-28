import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, json

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
Ptot = gen_df.p_max_mw.sum()
print('Ptot', Ptot)
base_load = net.load[['bus','p_mw']].copy()
total_bg = base_load.p_mw.sum()
print('total_bg', total_bg)

# Build graph of all branches
G = nx.Graph()
G.add_nodes_from(range(net.bus.shape[0]))
for idx,row in net.line.iterrows():
    if row.in_service:
        G.add_edge(int(row.from_bus), int(row.to_bus), key=('line',idx))
for idx,row in net.trafo.iterrows():
    if row.in_service:
        G.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',idx))
print('connected base', nx.is_connected(G))
# branches that disconnect
disconnect=[]
for br,key in list(G.edges(keys=True)):
    H=G.copy()
    H.remove_edge(*br)
    if not nx.is_connected(H):
        disconnect.append(key)
print('disconnecting branches count', len(disconnect), disconnect)

# Function set case
def prep(net, h=1.0, q=0.0):
    n = copy.deepcopy(net)
    total = total_bg*h + q
    n.load.p_mw = base_load.p_mw.values * h
    # set gen/sgen
    for gidx in n.gen.index:
        pmax = n.gen.at[gidx,'max_p_mw']
        n.gen.at[gidx,'p_mw'] = total * pmax / Ptot
    for sidx in n.sgen.index:
        pmax = n.sgen.at[sidx,'max_p_mw']
        n.sgen.at[sidx,'p_mw'] = total * pmax / Ptot
    # ext_grid slack, but set p_mw maybe
    for eidx in n.ext_grid.index:
        n.ext_grid.at[eidx,'p_mw'] = total * n.ext_grid.at[eidx,'max_p_mw'] / Ptot
    if q != 0:
        # add load at bus 6
        pp.create_load(n, 6, p_mw=q, q_mvar=0, name='datacenter')
    return n, total

# test base h=1 q=0
n,total = prep(net, 1.0, 0.0)
try:
    pp.rundcpp(n, check_connectivity=False, init='flat')
    print('base ok total', total)
    print('ext_grid res', n.res_ext_grid[['p_mw']])
    print('line flows sample')
    print(n.res_line[['p_from_mw','p_to_mw']].head())
    print('trafo flows')
    print(n.res_trafo[['p_hv_mw','p_lv_mw']])
except Exception as e:
    print('ERROR', e)
