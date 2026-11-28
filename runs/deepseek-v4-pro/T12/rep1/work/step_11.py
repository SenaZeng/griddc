import pandapower as pp, pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
load0 = net0.load.groupby('bus')['p_mw'].sum()
S = gens.p_max_mw.sum()

def build_net(exclude=None):
    net = pp.create_empty_network()
    for _, b in net0.bus.iterrows():
        pp.create_bus(net, vn_kv=b.vn_kv, name=b.name)
    for idx, l in net0.line.iterrows():
        if exclude is not None and exclude == ('line', idx): continue
        pp.create_line_from_parameters(net, from_bus=int(l.from_bus), to_bus=int(l.to_bus), length_km=float(l.length_km),
                                       r_ohm_per_km=float(l.r_ohm_per_km), x_ohm_per_km=float(l.x_ohm_per_km),
                                       c_nf_per_km=float(l.c_nf_per_km), max_i_ka=float(l.max_i_ka), index=int(idx))
    for idx, t in net0.trafo.iterrows():
        if exclude is not None and exclude == ('trafo', idx): continue
        pp.create_transformer_from_parameters(net, hv_bus=int(t.hv_bus), lv_bus=int(t.lv_bus), sn_mva=float(t.sn_mva),
                                              vn_hv_kv=float(t.vn_hv_kv), vn_lv_kv=float(t.vn_lv_kv),
                                              vk_percent=float(t.vk_percent), vkr_percent=float(t.vkr_percent),
                                              pfe_kw=float(t.pfe_kw), i0_percent=float(t.i0_percent),
                                              shift_degree=float(t.shift_degree), index=int(idx))
    pp.create_ext_grid(net, bus=12, vm_pu=1.0, va_degree=0.0, max_p_mw=1e9, min_p_mw=-1e9, max_q_mvar=1e9, min_q_mvar=-1e9)
    return net

def set_case(net, h, q):
    total_load = load0.sum()*h + q
    net.load.drop(net.load.index, inplace=True)
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for b,p in load0.items():
        if p: pp.create_load(net, bus=int(b), p_mw=float(p)*h, controllable=False)
    if q: pp.create_load(net, bus=7, p_mw=q, controllable=False)
    gen_bus = gens.groupby('bus')['p_max_mw'].sum()
    for b,pmax in gen_bus.items():
        pg = pmax*total_load/S
        if pg: pp.create_gen(net, bus=int(b), p_mw=float(pg), controllable=False)
    return net

h = 0.8835; q = 156.96140532
for exclude in [None, ('line',0), ('trafo',0)]:
    net=build_net(exclude); set_case(net,h,q); pp.rundcpp(net,check_connectivity=False,init='flat')
    if exclude is None:
        print('normal line0 p_from', net.res_line.loc[0,'p_from_mw'], 'trafo0', net.res_trafo.loc[0,'p_hv_mw'])
    else:
        print('exclude', exclude, 'line0?', 0 in net.res_line.index, 'trafo0', net.res_trafo.loc[0,'p_hv_mw'] if 0 in net.res_trafo.index else None)
    print('slack', net.res_ext_grid.p_mw.sum())
# compare with coeffs
with open('flow_coeffs.json') as f: recs=json.load(f)
h=0.8835; q=156.96140532
for bid in ['line_0','trafo_0','line_1']:
    coef=recs['normal'][bid]
    print(bid, 'pred', coef['alpha']*q+coef['beta']*h, 'alpha,beta', coef)
