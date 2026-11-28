import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
r = json.load(open('lp_result.json')); P=r['P']; disp=r['dispatch']
for i in range(len(net.gen)): net.gen.at[i,'p_mw']=disp[f'gen_{i}']
for i in range(len(net.sgen)): net.sgen.at[i,'p_mw']=disp[f'sgen_{i}']
pp.create_load(net, bus=1, p_mw=P)
def flows(n):
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
f = flows(net)
print('ext_grid p:', net.res_ext_grid.p_mw.values)
viol = np.abs(f)-limits.normal_mw.values
print('base max violation:', viol.max(), 'at', limits.branch_id[viol.argmax()])
worst=-1e9; worstk=None
for k in range(len(limits)):
    bid=limits.branch_id[k]
    typ,idx = bid.split('_'); idx=int(idx)
    tab = net.line if typ=='line' else net.trafo
    tab.at[idx,'in_service']=False
    # connectivity check
    import networkx as nx
    H=nx.Graph(); H.add_nodes_from(range(len(net.bus)))
    for _,row in net.line[net.line.in_service].iterrows(): H.add_edge(int(row.from_bus),int(row.to_bus))
    for _,row in net.trafo[net.trafo.in_service].iterrows(): H.add_edge(int(row.hv_bus),int(row.lv_bus))
    if nx.is_connected(H):
        fc = flows(net)
        keep=[l for l in range(len(limits)) if l!=k]
        v = (np.abs(fc[keep])-limits.emergency_mw.values[keep]).max()
        if v>worst: worst=v; worstk=bid
    tab.at[idx,'in_service']=True
print('worst contingency violation:', worst, 'at outage', worstk)
print('P =', P)