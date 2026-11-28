code = r'''
import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx
np.set_printoptions(precision=4, suppress=True)

net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
Pmax = gen_df.p_max_mw.values
Ptot = Pmax.sum()
BG = net.load.p_mw.sum()

for c in net.line.columns:
    if c.endswith('_percent') and c!='in_service':
        pass
net.line['max_i_ka'] = 9999.0  # unused anyway for dcpf

# ensure dispatch columns
def set_dispatch(net, P):
    for i,row in gen_df.iterrows():
        g = float(row.p_max_mw)*P/Ptot
        gid = row.gen_id
        kind, idx = gid.rsplit('_',1); idx=int(idx)
        if kind=='gen': net.gen.at[idx,'p_mw'] = g
        elif kind=='sgen': net.sgen.at[idx,'p_mw'] = g
        elif kind=='ext_grid': pass  # slack
# add datacenter load
dc_idx = pp.create_load(net, bus=13, p_mw=0.0, q_mvar=0.0, name='datacenter')

branches = []
for i in net.line.index: branches.append(('line', i))
for i in net.trafo.index: branches.append(('trafo', i))

def set_state(net, out=None):
    for t,i in branches:
        net[t].at[i,'in_service'] = True
    if out is not None:
        net[out[0]].at[out[1],'in_service'] = False

def connected(net, out=None):
    G = nx.Graph()
    G.add_nodes_from(net.bus.index)
    for t,i in branches:
        if out is not None and (t,i)==out: continue
        if t=='line':
            G.add_edge(net.line.at[i,'from_bus'], net.line.at[i,'to_bus'])
        else:
            G.add_edge(net.trafo.at[i,'hv_bus'], net.trafo.at[i,'lv_bus'])
    return nx.is_connected(G)

def flows(net, P):
    set_dispatch(net, P)
    net.load.at[dc_idx,'p_mw'] = P - BG
    pp.rundcpp(net)
    out = {}
    for t,i in branches:
        if not net[t].at[i,'in_service']:
            out[(t,i)] = None; continue
        if t=='line': out[(t,i)] = net.res_line.at[i,'p_from_mw']
        else: out[(t,i)] = net.res_trafo.at[i,'p_hv_mw']
    return out

print('connected base:', connected(net))
set_state(net)
f0 = flows(net, BG)
f1 = flows(net, BG+100.0)
print('ext grid p in case1:', net.res_ext_grid.p_mw.values)
# check linearity of ext grid: should be 197*P/Ptot
print('expected ext', 197*(BG+100)/Ptot)
'''
open('step_b.py','w').write(code)
exec(compile(code,'s','exec'))
