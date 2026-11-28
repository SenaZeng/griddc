import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); S=gens.p_max_mw.sum(); ht=0.48; P=372.4719423288509
net=pp.create_empty_network(sn_mva=net0.sn_mva)
for _, b in net0.bus.iterrows(): pp.create_bus(net, vn_kv=b.vn_kv, index=b.name)
for _, l in net0.line.iterrows(): pp.create_line_from_parameters(net, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km, r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka, index=l.name)
for _, tr in net0.trafo.iterrows(): pp.create_transformer_from_parameters(net, hv_bus=tr.hv_bus, lv_bus=tr.lv_bus, sn_mva=tr.sn_mva, vn_hv_kv=tr.vn_hv_kv, vn_lv_kv=tr.vn_lv_kv, vk_percent=tr.vk_percent, vkr_percent=tr.vkr_percent, pfe_kw=tr.pfe_kw, i0_percent=tr.i0_percent, shift_degree=tr.shift_degree, index=tr.name)
pp.create_ext_grid(net, bus=12, vm_pu=1.0)
for _, load in net0.load.iterrows(): pp.create_load(net, bus=load.bus, p_mw=load.p_mw*ht, q_mvar=0)
pp.create_load(net, bus=0, p_mw=P, q_mvar=0)
total=net0.load.p_mw.sum()*ht+P
for _,g in gens.iterrows(): pp.create_sgen(net, bus=g.bus, p_mw=g.p_max_mw/S*total, q_mvar=0)
pp.rundcpp(net)
flow=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
limits=pd.read_csv('limits.csv')['normal_mw'].values
print('slack', net.res_ext_grid.p_mw.values)
print('line_0 flow', flow[0], 'limit', limits[0], 'margin', abs(flow[0])-limits[0])
print('max margin', np.max(np.abs(flow)-limits))
