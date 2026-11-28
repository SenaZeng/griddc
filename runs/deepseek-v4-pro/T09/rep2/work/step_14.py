import pandapower as pp, numpy as np

net0 = pp.from_json('network.json')
slack=12
buses=list(net0.bus.index)
# We'll compute A using default trafo_model='t' quickly with a function. Use base created from net but set ext_grid.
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
nl=len(net0.line); nt=len(net0.trafo); nb=len(buses)
A = np.zeros((nl+nt, nb))
for col,i in enumerate(buses):
    if i==slack: continue
    net=base.deepcopy()
    pp.create_sgen(net, bus=i, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(net)  # default
    A[:nl,col]=net.res_line.p_from_mw.values
    A[nl:,col]=net.res_trafo.p_hv_mw.values
A_old=np.load('A.npy')
print('max diff A default vs pi', np.max(np.abs(A-A_old)))
np.save('A_default.npy', A)
print('saved A_default')
