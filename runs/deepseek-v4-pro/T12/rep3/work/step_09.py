import pandapower as pp
import pandas as pd, numpy as np, json, networkx as nx, time, os, warnings
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Ptot = gens.p_max_mw.sum()
Bg = net.load.p_mw.sum()
gen_pmax = net.gen.max_p_mw.values.astype(float)
sgen_pmax = net.sgen.max_p_mw.values.astype(float)
# setup
net.gen['min_p_mw'] = 0.0
net.sgen['min_p_mw'] = 0.0
net.ext_grid['min_p_mw'] = -1e9
net.ext_grid['max_p_mw'] = 1e9

line_indices = list(range(len(net.line)))
trafo_indices = list(range(len(net.trafo)))

def set_case(h, x):
    total_load = h*Bg + x
    s = total_load / Ptot
    net.gen.p_mw = gen_pmax * s
    net.sgen.p_mw = sgen_pmax * s
    for idx in net.load.index:
        bus = int(net.load.at[idx,'bus'])
        base = net.load.at[idx,'p_mw']
        val = h*base
        if bus == 7:
            val += x
        net.load.at[idx,'p_mw'] = val

def run_flows():
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
    lf = {i: net.res_line.at[i,'p_from_mw'] for i in line_indices}
    tf = {i: net.res_trafo.at[i,'p_hv_mw'] for i in trafo_indices}
    return lf, tf

def get_coeffs(outage=None):
    # outage = (type, idx) or None
    if outage is not None:
        typ, idx = outage
        if typ=='line':
            net.line.at[idx,'in_service']=False
        else:
            net.trafo.at[idx,'in_service']=False
    set_case(1.0, 0.0)
    lf_bg, tf_bg = run_flows()
    set_case(0.0, 1.0)
    lf_dc, tf_dc = run_flows()
    if outage is not None:
        typ, idx = outage
        if typ=='line':
            net.line.at[idx,'in_service']=True
        else:
            net.trafo.at[idx,'in_service']=True
    return (lf_bg, tf_bg), (lf_dc, tf_dc)

# Connectivity list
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
    MG2=MG.copy()
    MG2.remove_edge(u,v,key=(typ,idx))
    connected.append(nx.is_connected(MG2))
print('connected outages count', sum(connected))

# Normal coeffs
print('computing normal...')
(bg_l, bg_t), (dc_l, dc_t) = get_coeffs(None)
# save
res = {'branch_ids': branch_ids, 'connected': connected,
       'bg_line': bg_l, 'bg_trafo': bg_t, 'dc_line': dc_l, 'dc_trafo': dc_t,
       'outages': {}}
for b, conn in zip(branch_ids, connected):
    if not conn:
        continue
    typ, idx = b.split('_')[0], int(b.split('_')[1])
    print('computing outage', b)
    (bl, bt), (dl, dt) = get_coeffs((typ,idx))
    res['outages'][b] = {'bg_line': bl, 'bg_trafo': bt, 'dc_line': dl, 'dc_trafo': dt}

np.savez_compressed('coeffs.npz', res=np.array([0])) # placeholder
# Save using json for dict of arrays? Use pickle or npz with object.
import pickle
with open('coeffs.pkl','wb') as f:
    pickle.dump(res, f)
print('saved coeffs.pkl')
# Print some normal coefficients for line_9 etc
print('normal line_9 bg/dc', bg_l[9], dc_l[9])
print('normal line_10 bg/dc', bg_l[10], dc_l[10])
print('normal trafo_0', bg_t[0], dc_t[0])
