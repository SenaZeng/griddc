import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
net2 = pp.create_empty_network()
for _, b in net.bus.iterrows():
    pp.create_bus(net2, vn_kv=b.vn_kv, name=b.name, index=b.name, geodata=None)
for _, l in net.line.iterrows():
    pp.create_line_from_parameters(net2, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km,
        r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km,
        max_i_ka=l.max_i_ka, name=l.name, index=l.name)
for _, t in net.trafo.iterrows():
    pp.create_transformer_from_parameters(net2, hv_bus=t.hv_bus, lv_bus=t.lv_bus, sn_mva=t.sn_mva,
        vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv, vk_percent=t.vk_percent, vkr_percent=t.vkr_percent,
        pfe_kw=t.pfe_kw, i0_percent=t.i0_percent, shift_degree=t.shift_degree, name=t.name, index=t.name)
load_by_bus = net.load.groupby('bus').p_mw.sum()
for b, p in load_by_bus.items():
    pp.create_load(net2, bus=int(b), p_mw=float(p), q_mvar=0.0, name=f'load_{b}')
pp.create_ext_grid(net2, bus=12, vm_pu=1.0, va_degree=0.0, name='slack', max_p_mw=1e9, min_p_mw=-1e9)
for idx, g in gens.iterrows():
    pp.create_sgen(net2, bus=int(g.bus), p_mw=0.0, q_mvar=0.0, name=g.gen_id)
print(net2.sgen[['bus','name','p_mw']].to_string())
Pmax_total = gens.p_max_mw.sum()

def set_scenario(h, y):
    total_load = h*load_by_bus.sum() + y
    for idx in net2.load.index:
        b = int(net2.load.at[idx,'bus'])
        p = h * load_by_bus.get(b, 0.0)
        if b == 6:
            p += y
        net2.load.at[idx,'p_mw'] = p
    for idx in net2.sgen.index:
        gmax = net2.sgen.at[idx,'name']
        pmax = gens.loc[gens.gen_id==gmax,'p_max_mw'].values[0]
        net2.sgen.at[idx,'p_mw'] = pmax * total_load / Pmax_total
    net2.ext_grid.at[0,'p_mw'] = 0.0

set_scenario(1.0, 0.0)
pp.rundcpp(net2, trafo_model='pi', calculate_voltage_angles=True)
print('run ok')
print('res_line pl_mw head:')
print(net2.res_line[['from_bus','to_bus','pl_mw']].head(10).to_string())
print('res_trafo pl_mw')
print(net2.res_trafo[['hv_bus','lv_bus','pl_mw']].to_string())
print('res_ext_grid', net2.res_ext_grid[['bus','p_mw']].to_string())
print('slack p', net2.res_ext_grid.p_mw.sum())
print('line flows sum?', net2.res_line.pl_mw.sum())