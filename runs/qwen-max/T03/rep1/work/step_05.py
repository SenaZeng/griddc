import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
L = float(net0.load.p_mw.sum()); Ptot=float(gens.p_max_mw.sum())
branch_ids=list(lim.branch_id)
def make_net(Pdc):
    net=copy.deepcopy(net0); net.gen=net.gen.iloc[0:0]; net.sgen=net.sgen.iloc[0:0]
    total=L+Pdc
    for _,g in gens.iterrows():
        if g.gen_id.startswith('ext_grid'): continue
        pp.create_sgen(net,bus=int(g.bus),p_mw=g.p_max_mw*total/Ptot,q_mvar=0)
    pp.create_load(net,bus=1,p_mw=Pdc,q_mvar=0)
    return net
def flows(net):
    pp.rundcpp(net)
    f={f'line_{i}':net.res_line.at[i,'p_from_mw'] for i in net.line.index}
    f.update({f'trafo_{i}':net.res_trafo.at[i,'p_hv_mw'] for i in net.trafo.index})
    return f
def conn(bid):
    H=nx.MultiGraph(); H.add_nodes_from(net0.bus.index)
    for _,r in lim.iterrows():
        if r.branch_id!=bid: H.add_edge(r.from_bus,r.to_bus)
    return nx.is_connected(H)
def worst(P):
    w=0; wl=None
    f=flows(make_net(P))
    for _,r in lim.iterrows():
        v=abs(f[r.branch_id])/r.normal_mw
        if v>w: w,wl=v,('base',r.branch_id)
    for bid in branch_ids:
        if not conn(bid): continue
        typ,idx=bid.split('_'); idx=int(idx)
        n=make_net(P)
        (n.line if typ=='line' else n.trafo).at[idx,'in_service']=False
        fo=flows(n)
        for _,r in lim.iterrows():
            if r.branch_id==bid: continue
            v=abs(fo[r.branch_id])/r.emergency_mw
            if v>w: w,wl=v,(bid,r.branch_id)
    return w,wl
P=144.89807011007034
print('at P:',worst(P))
print('at P+0.01:',worst(P+0.01))
print('at P-0.01:',worst(P-0.01))
json.dump({'value': round(P,2)}, open('answer.json','w'))
print(open('answer.json').read())