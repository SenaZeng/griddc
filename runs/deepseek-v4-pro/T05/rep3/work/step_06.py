import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp
import networkx as nx

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
load0 = pp.from_json('network.json').load
Pload_total = load0.p_mw.sum()
load_by_bus = load0.groupby('bus')['p_mw'].sum().to_dict()
genmax_by_bus = gens.groupby('bus')['p_max_mw'].sum().to_dict()

def build_net(Pdc):
    net = pp.from_json('network.json')
    # clear load, gen, sgen; keep ext_grid? yes.
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    # add loads
    for b, p in load_by_bus.items():
        val = p + (Pdc if b==2 else 0.0)
        if val != 0:
            pp.create_load(net, b, p_mw=val, q_mvar=0, name='load_b{}'.format(b))
    # add gens
    totalP = Pload_total + Pdc
    for _, g in gens.iterrows():
        pg = g.p_max_mw * totalP / Pmax_total
        if pg != 0:
            pp.create_gen(net, int(g.bus), p_mw=pg, vm_pu=1.0, name=str(g.gen_id))
    # ensure ext_grid at bus12? existing maybe there. if ext_grid dropped? no.
    return net

def run_flows(net):
    rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    line_flows = net.res_line.p_from_mw.values.copy()
    trafo_flows = net.res_trafo.p_hv_mw.values.copy()
    return line_flows, trafo_flows

net = build_net(0.0)
lf, tf = run_flows(net)
print('ext_grid res', net.res_ext_grid)
print('line flows Pdc=0')
for i,f in enumerate(lf):
    lim = limits.loc[limits.branch_id==f'line_{i}','normal_mw'].values[0]
    print(f'line_{i} {f:10.4f} limit {lim:8.3f} ratio {abs(f)/lim:8.4f}')
print('trafo flows')
for i,f in enumerate(tf):
    lim = limits.loc[limits.branch_id==f'trafo_{i}','normal_mw'].values[0]
    print(f'trafo_{i} {f:10.4f} limit {lim:8.3f} ratio {abs(f)/lim:8.4f}')
