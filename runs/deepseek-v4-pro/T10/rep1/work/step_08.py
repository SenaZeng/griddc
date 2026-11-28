import pandapower as pp, pandas as pd, numpy as np
import json, copy
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')

net2 = pp.create_empty_network()
for _, b in net.bus.iterrows():
    pp.create_bus(net2, vn_kv=b.vn_kv, name=b.name, index=b.name, geodata=None)
for _, l in net.line.iterrows():
    pp.create_line_from_parameters(net2, from_bus=int(l.from_bus), to_bus=int(l.to_bus), length_km=l.length_km,
        r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km,
        max_i_ka=l.max_i_ka, name=l.name, index=l.name)
for _, t in net.trafo.iterrows():
    pp.create_transformer_from_parameters(net2, hv_bus=int(t.hv_bus), lv_bus=int(t.lv_bus), sn_mva=t.sn_mva,
        vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv, vk_percent=t.vk_percent, vkr_percent=t.vkr_percent,
        pfe_kw=t.pfe_kw, i0_percent=t.i0_percent, shift_degree=t.shift_degree, name=t.name, index=t.name)
load_by_bus = net.load.groupby('bus').p_mw.sum()
for b, p in load_by_bus.items():
    pp.create_load(net2, bus=int(b), p_mw=float(p), q_mvar=0.0, name=f'load_{b}')
pp.create_ext_grid(net2, bus=12, vm_pu=1.0, va_degree=0.0, name='slack', max_p_mw=1e9, min_p_mw=-1e9)
for _, g in gens.iterrows():
    pp.create_sgen(net2, bus=int(g.bus), p_mw=0.0, q_mvar=0.0, name=g.gen_id)

Pmax_total = gens.p_max_mw.sum()

def run_scenario(h, y):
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
    pp.rundcpp(net2, trafo_model='pi', calculate_voltage_angles=True)
    line_flows = net2.res_line['p_from_mw'].values.copy()
    trafo_flows = net2.res_trafo['p_hv_mw'].values.copy()
    return np.concatenate([line_flows, trafo_flows])

F10 = run_scenario(1.0, 0.0)
F01 = run_scenario(0.0, 1.0)
F_test = run_scenario(0.53, 137.0)
pred = 0.53*F10 + 137.0*F01
print('max diff test', np.max(np.abs(F_test-pred)))
print('A (h=1,y=0) first 10', F10[:10])
print('B (h=0,y=1) first 10', F01[:10])
# Save A,B and load L0
np.savez('/work/coeff.npz', A=F10, B=F01, L0=load_by_bus.sum())
# check limits match branch ids order
print('limits head', limits.head())
print('nlines/trafos', len(net.line), len(net.trafo), len(limits))
# print all coefficients and limits
for i,row in limits.iterrows():
    k=i
    print(row.branch_id, 'lim', row.normal_mw, 'A', F10[k], 'B', F01[k], 'Aabs', abs(F10[k]))
print('max h load', load_profile.h.max(), 'min', load_profile.h.min())
print('L0', load_by_bus.sum())