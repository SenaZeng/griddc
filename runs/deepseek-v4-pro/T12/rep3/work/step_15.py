import pandapower as pp
import pandas as pd, numpy as np, json, networkx as nx, time, os, warnings, pickle
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Ptot = float(gens.p_max_mw.sum())
Bg = float(net.load.p_mw.sum())
gen_pmax = net.gen.max_p_mw.values.astype(float).copy()
sgen_pmax = net.sgen.max_p_mw.values.astype(float).copy()
# setup
net.gen['min_p_mw'] = 0.0
net.sgen['min_p_mw'] = 0.0
net.ext_grid['min_p_mw'] = -1e9
net.ext_grid['max_p_mw'] = 1e9

line_count = len(net.line)
trafo_count = len(net.trafo)

def set_case(h, x):
    total_load = h*Bg + x
    s = total_load / Ptot
    net.gen.p_mw = gen_pmax * s
    net.sgen.p_mw = sgen_pmax * s
    # assign loads by base scaling + dc at bus7
    net.load['p_mw'] = h * net.load['p_mw'].where(False, 0.0)  # no
    for idx in net.load.index:
        base = float(net.load.at[idx,'p_mw'] if False else 0)
    # Let's use original base stored
    # Actually simpler: net.load has original p_mw. We'll restore base each time from a saved copy.
    for idx in net.load.index:
        base = base_loads[idx]
        val = h*base
        if int(net.load.at[idx,'bus']) == 7:
            val += x
        net.load.at[idx,'p_mw'] = val

base_loads = net.load['p_mw'].astype(float).copy()

def set_case(h, x):
    total_load = h*Bg + x
    s = total_load / Ptot
    net.gen.p_mw = gen_pmax * s
    net.sgen.p_mw = sgen_pmax * s
    for idx in net.load.index:
        val = h*base_loads[idx]
        if int(net.load.at[idx,'bus']) == 7:
            val += x
        net.load.at[idx,'p_mw'] = val

def run_flows():
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
    lf = {i: float(net.res_line.at[i,'p_from_mw']) for i in range(line_count)}
    tf = {i: float(net.res_trafo.at[i,'p_hv_mw']) for i in range(trafo_count)}
    return lf, tf

# Connectivity
MG = nx.MultiGraph()
MG.add_nodes_from(net.bus.index.tolist())
for i,row in net.line.iterrows():
    if row.in_service:
        MG.add_edge(int(row.from_bus), int(row.to_bus), key=('line',i))
for i,row in net.trafo.iterrows():
    if row.in_service:
        MG.add_edge(int(row.hv_bus), int(row.lv_bus), key=('trafo',i))

branch_ids = limits.branch_id.tolist()
connected=[]
for b in branch_ids:
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    if typ=='line':
        u=int(net.line.at[idx,'from_bus']); v=int(net.line.at[idx,'to_bus'])
    else:
        u=int(net.trafo.at[idx,'hv_bus']); v=int(net.trafo.at[idx,'lv_bus'])
    MG2=MG.copy(); MG2.remove_edge(u,v,key=(typ,idx))
    connected.append(nx.is_connected(MG2))

res = {'branch_ids': branch_ids, 'connected': connected,
       'bg_line': None, 'bg_trafo': None, 'dc_line': None, 'dc_trafo': None,
       'outages': {}}

def get_coeffs(outage=None):
    if outage is not None:
        typ, idx = outage
        if typ=='line':
            net.line.at[idx,'in_service']=False
        else:
            net.trafo.at[idx,'in_service']=False
    try:
        set_case(1.0, 0.0)
        bg_l, bg_t = run_flows()
        set_case(0.0, 1.0)
        dc_l, dc_t = run_flows()
        return (bg_l, bg_t), (dc_l, dc_t)
    finally:
        if outage is not None:
            typ, idx = outage
            if typ=='line':
                net.line.at[idx,'in_service']=True
            else:
                net.trafo.at[idx,'in_service']=True

print('computing normal')
(bg_l, bg_t), (dc_l, dc_t) = get_coeffs(None)
res['bg_line']=bg_l; res['bg_trafo']=bg_t; res['dc_line']=dc_l; res['dc_trafo']=dc_t
print('normal line_12 bg/dc', bg_l[12], dc_l[12])
print('normal line_9 bg/dc', bg_l[9], dc_l[9])

for b, conn in zip(branch_ids, connected):
    if not conn:
        print('skip disconnected', b)
        continue
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    (bl,bt),(dl,dt)=get_coeffs((typ,idx))
    res['outages'][b]={'bg_line':bl,'bg_trafo':bt,'dc_line':dl,'dc_trafo':dt}
    if b=='line_0':
        print('line_0 outage line_12', bl[12], dl[12])
    print('computed', b)

with open('coeffs_v2.pkl','wb') as f:
    pickle.dump(res, f)
print('saved coeffs_v2.pkl')

# validate line_0 line_12 by rerun
net2=pp.from_json('network.json')
# We'll trust.
