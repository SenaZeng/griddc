import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, copy, time

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
ans = json.load(open('answer.json'))
d = np.array(ans['d']); r = np.array(ans['r'])
P=158.4; T=168
cap_total = gens.p_max_mw.sum()
base_load = net0.load.p_mw.copy(); Lbase = base_load.sum()
net = copy.deepcopy(net0)
dc_idx = pp.create_load(net, bus=6, p_mw=0.0, q_mvar=0.0)

def parse(gid):
    tab, idx = gid.rsplit('_',1); return tab, int(idx)

def connected(outage):
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,row in net.line.iterrows():
        if outage==('line',i): continue
        G.add_edge(row.from_bus,row.to_bus)
    for i,row in net.trafo.iterrows():
        if outage==('trafo',i): continue
        G.add_edge(row.hv_bus,row.lv_bus)
    return nx.is_connected(G)

outages=[None]+[(row.branch_id.rsplit('_',1)[0], int(row.branch_id.rsplit('_',1)[1])) for _,row in limits.iterrows()]
outages=[o for o in outages if connected(o)]
print('scenarios', len(outages))

t0=time.time()
worst_norm=-1e9; worst_emg=-1e9; worst_bal=0
for t in range(T):
    h=prof.h.values[t]; x=P-d[t]+r[t]
    total=h*Lbase+x; frac=total/cap_total
    net.load.loc[base_load.index,'p_mw']=h*base_load.values
    net.load.loc[base_load.index,'q_mvar']=0.0
    net.load.loc[dc_idx,'p_mw']=x; net.load.loc[dc_idx,'q_mvar']=0.0
    for _,g in gens.iterrows():
        tab,idx=parse(g.gen_id); net[tab].loc[idx,'p_mw']=g.p_max_mw*frac
    net.sgen.q_mvar=0.0; net.gen.q_mvar=0.0
    for out in outages:
        if out is not None: net[out[0]].loc[out[1],'in_service']=False
        pp.rundcpp(net)
        for _,row in limits.iterrows():
            tab,idx=row.branch_id.rsplit('_',1); idx=int(idx)
            if out==(tab,idx): continue
            if tab=='line': f=net.res_line.loc[idx,'p_from_mw']
            else: f=net.res_trafo.loc[idx,'p_hv_mw']
            lim=row.normal_mw if out is None else row.emergency_mw
            m=abs(f)-lim
            if out is None: worst_norm=max(worst_norm,m)
            else: worst_emg=max(worst_emg,m)
        if out is None:
            worst_bal=max(worst_bal, abs(net.res_ext_grid.p_mw.sum()-197.0*frac))
        if out is not None: net[out[0]].loc[out[1],'in_service']=True
print('time', time.time()-t0)
print('worst normal margin (MW over limit):', worst_norm)
print('worst emergency margin:', worst_emg)
print('ext_grid balance err:', worst_bal)