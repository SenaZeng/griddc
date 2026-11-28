import pandapower as pp, pandas as pd, numpy as np
# Explicit model for a given hour with all generators.csv as fixed sgens and dummy slack.
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
S = gens.p_max_mw.sum()
lp = pd.read_csv('load_profile.csv')
sol = np.load('flex_sol.npz'); P=float(sol['P']); d=sol['d']; r=sol['r']; x=sol['x']
t = 104  # 0-based hour 104 (1-based 105? one of binding high h)
ht = lp['h'].values[t]; xv = x[t]
print('check hour', t+1, 'h', ht, 'x', xv)
# build net preserving bus/line/trafo
net = pp.create_empty_network(sn_mva=net0.sn_mva)
for _, b in net0.bus.iterrows():
    pp.create_bus(net, vn_kv=b.vn_kv, name=b.get('name',None), index=b.name)
for _, l in net0.line.iterrows():
    pp.create_line_from_parameters(net, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km,
      r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka, index=l.name)
for _, tr in net0.trafo.iterrows():
    pp.create_transformer_from_parameters(net, hv_bus=tr.hv_bus, lv_bus=tr.lv_bus, sn_mva=tr.sn_mva,
      vn_hv_kv=tr.vn_hv_kv, vn_lv_kv=tr.vn_lv_kv, vk_percent=tr.vk_percent, vkr_percent=tr.vkr_percent,
      pfe_kw=tr.pfe_kw, i0_percent=tr.i0_percent, shift_degree=tr.shift_degree, index=tr.name)
# dummy slack at bus 12; will be zero because balanced
pp.create_ext_grid(net, bus=12, vm_pu=1.0, index=999)
# background loads scaled
for _, load in net0.load.iterrows():
    pp.create_load(net, bus=load.bus, p_mw=load.p_mw*ht, q_mvar=0, index=None)
# data center at bus 0
pp.create_load(net, bus=0, p_mw=xv, q_mvar=0)
# generators from generators.csv as sgens with rule A output
total_load = net0.load.p_mw.sum()*ht + xv
for _, g in gens.iterrows():
    out = g.p_max_mw/S * total_load
    pp.create_sgen(net, bus=g.bus, p_mw=out, q_mvar=0)
pp.rundcpp(net)
flow = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('slack p', net.res_ext_grid.p_mw.values)
# compare to A@inj formula
A=np.load('A.npy'); buses=list(net0.bus.index); G=gens.groupby('bus')['p_max_mw'].sum().to_dict(); L=net0.load.groupby('bus')['p_mw'].sum(); B=L.sum(); Ldict=L.to_dict()
H=np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D=np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha=A@H; beta=A@D
flow_formula=alpha*ht+beta*xv
print('max diff', np.max(np.abs(flow-flow_formula)))
lims=pd.read_csv('limits.csv')['normal_mw'].values
print('max flow limit margin', np.max(np.abs(flow)-lims))
