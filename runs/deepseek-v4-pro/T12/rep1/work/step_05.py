import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, time

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
loads0 = pd.read_csv('network.json') # no
load0 = net0.load.groupby('bus')['p_mw'].sum()
S = gens.p_max_mw.sum()
print('S', S, 'load total', load0.sum())
# create clean net function
def build_net(topology_exclude=None):
    net = pp.create_empty_network()
    # copy buses
    for _, b in net0.bus.iterrows():
        pp.create_bus(net, vn_kv=b.vn_kv, name=b.name, index=pp.get_free_id(net.bus))
    # add lines
    for idx, l in net0.line.iterrows():
        if topology_exclude is not None and topology_exclude == ('line', idx):
            continue
        pp.create_line_from_parameters(net, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km,
                                       r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km,
                                       c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka,
                                       index=idx if topology_exclude is None else None)
    for idx, t in net0.trafo.iterrows():
        if topology_exclude is not None and topology_exclude == ('trafo', idx):
            continue
        pp.create_transformer_from_parameters(net, hv_bus=t.hv_bus, lv_bus=t.lv_bus, sn_mva=t.sn_mva,
                                              vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv,
                                              vk_percent=t.vk_percent, vkr_percent=t.vkr_percent,
                                              pfe_kw=t.pfe_kw, i0_percent=t.i0_percent,
                                              shift_degree=t.shift_degree,
                                              index=idx if topology_exclude is None else None)
    # ext_grid slack at bus 12 with wide bounds
    pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0.0, max_p_mw=1e9, min_p_mw=-1e9, max_q_mvar=1e9, min_q_mvar=-1e9)
    return net

def set_case(net, h, q):
    total_load = load0.sum()*h + q
    # clear existing loads/gens
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    # loads
    for b, p in load0.items():
        if p == 0: continue
        pp.create_load(net, bus=b, p_mw=p*h, controllable=False)
    if q != 0:
        pp.create_load(net, bus=7, p_mw=q, controllable=False)
    # gens
    gen_bus = gens.groupby('bus')['p_max_mw'].sum()
    for b, pmax in gen_bus.items():
        pg = pmax * total_load / S
        if pg != 0:
            pp.create_gen(net, bus=b, p_mw=pg, controllable=False)
    return net

def run_case(exclude=None, h=1.0, q=0.0):
    net = build_net(exclude)
    set_case(net, h, q)
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return net

net = run_case()
print('res gen ext', net.res_ext_grid)
print('line flows head', net.res_line[['p_from_mw','p_to_mw']].head())
print('trafo flows', net.res_trafo[['p_hv_mw','p_lv_mw']])
print('sum load', net.res_load.p_mw.sum(), 'sum gen', net.res_gen.p_mw.sum())
print('slack', net.res_ext_grid.p_mw.sum())
