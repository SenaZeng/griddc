import pandapower as pp, pandas as pd, numpy as np
A = np.load('A.npy')
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
S = gens.p_max_mw.sum()
G = gens.groupby('bus')['p_max_mw'].sum().to_dict()
L = net0.load.groupby('bus')['p_mw'].sum()
B = L.sum()
load_by_bus = L.to_dict()
buses = list(net0.bus.index)
slack=12
# choose h=0.8, x=150
h=0.8; x=150
inj = np.zeros(len(buses))
for idx,b in enumerate(buses):
    inj[idx] = (G.get(b,0)/S)*(B*h+x) - (load_by_bus.get(b,0)*h + (x if b==0 else 0))
print('sum inj', inj.sum())
flowA = A @ inj
# build net matching injection
net = pp.create_empty_network(sn_mva=net0.sn_mva)
for _, b in net0.bus.iterrows():
    pp.create_bus(net, vn_kv=b.vn_kv, name=b.get('name',None), index=b.name)
for _, l in net0.line.iterrows():
    pp.create_line_from_parameters(net, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km,
      r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka, index=l.name)
for _, t in net0.trafo.iterrows():
    pp.create_transformer_from_parameters(net, hv_bus=t.hv_bus, lv_bus=t.lv_bus, sn_mva=t.sn_mva,
      vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv, vk_percent=t.vk_percent, vkr_percent=t.vkr_percent,
      pfe_kw=t.pfe_kw, i0_percent=t.i0_percent, shift_degree=t.shift_degree, index=t.name)
pp.create_ext_grid(net, bus=slack, vm_pu=1.0)
# create loads/sgens representing net injection:
for b in buses:
    p_inj = inj[buses.index(b)]
    # if p_inj negative => load; if positive => sgen
    if abs(p_inj)>1e-12:
        if p_inj < 0:
            pp.create_load(net, bus=b, p_mw=-p_inj, q_mvar=0)
        else:
            pp.create_sgen(net, bus=b, p_mw=p_inj, q_mvar=0)
pp.rundcpp(net, trafo_model='pi')
flow_pp = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('max diff', np.max(np.abs(flowA-flow_pp)))
print('sum inj', inj.sum(), 'slack', net.res_ext_grid.p_mw.values)
print('flowA', flowA[:5])
print('flowpp', flow_pp[:5])
