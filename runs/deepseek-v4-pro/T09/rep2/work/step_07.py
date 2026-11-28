import pandapower as pp, pandas as pd, numpy as np

net0 = pp.from_json('network.json')
slack = 12
# create base net: same bus/line/trafo, no elements except ext_grid at slack
base = pp.create_empty_network(sn_mva=net0.sn_mva)
for _, b in net0.bus.iterrows():
    pp.create_bus(base, vn_kv=b.vn_kv, name=b.get('name', None), index=b.name)
for _, l in net0.line.iterrows():
    pp.create_line_from_parameters(base, from_bus=l.from_bus, to_bus=l.to_bus,
        length_km=l.length_km, r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km,
        c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka, index=l.name)
for _, t in net0.trafo.iterrows():
    pp.create_transformer_from_parameters(base, hv_bus=t.hv_bus, lv_bus=t.lv_bus,
        sn_mva=t.sn_mva, vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv,
        vk_percent=t.vk_percent, vkr_percent=t.vkr_percent,
        pfe_kw=t.pfe_kw, i0_percent=t.i0_percent, shift_degree=t.shift_degree, index=t.name)
pp.create_ext_grid(base, bus=slack, vm_pu=1.0, index=0)

buses = list(net0.bus.index)
nb = len(buses)
nl = len(net0.line)
nt = len(net0.trafo)
A = np.zeros((nl+nt, nb))
for col, i in enumerate(buses):
    if i == slack:
        continue
    net = base.deepcopy()  # or create each time? deepcopy base is okay
    # add a generator at bus i injecting 1 MW
    pp.create_sgen(net, bus=i, p_mw=1.0, q_mvar=0.0)
    try:
        pp.rundcpp(net, trafo_model='pi')
    except Exception as e:
        print('err bus', i, e)
        raise
    A[:nl, col] = net.res_line.p_from_mw.values
    A[nl:, col] = net.res_trafo.p_hv_mw.values
print('A shape', A.shape)
print('max abs A', np.max(np.abs(A)))
print('A first rows')
print(A[:5])
np.save('A.npy', A)
