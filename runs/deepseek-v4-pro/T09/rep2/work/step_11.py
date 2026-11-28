import numpy as np, pandas as pd, pandapower as pp, json
sol = np.load('flex_sol.npz')
P=float(sol['P']); d=sol['d']; r=sol['r']; x=sol['x']; T=len(d)
print('P', P)
C=np.cumsum(d); R=np.cumsum(r)
print('d<=0.3P', np.all(d <= 0.3*P+1e-9), 'r<=0.15P', np.all(r <= 0.15*P+1e-9))
print('d,r>=0', np.all(d>=-1e-9), np.all(r>=-1e-9))
print('R<=C all', np.all(R <= C+1e-8))
lower_ok=True
for t1 in range(1,T+1):
    s=t1-6
    if s<=0: continue
    if R[t1-1] < C[s-1]-1e-8: lower_ok=False; print('lower fail', t1)
print('lower ok', lower_ok)
print('final', R[-1]-C[-1])
print('x>=0', np.all(x>= -1e-9))
# gen cap
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
S=gens.p_max_mw.sum(); B=net.load.groupby('bus')['p_mw'].sum().sum()
h = pd.read_csv('load_profile.csv')['h'].values
print('x <= S-Bh?', np.all(x <= S-B*h+1e-8))
# line flows using A and beta
A = np.load('A.npy')
buses=list(net.bus.index)
G=gens.groupby('bus')['p_max_mw'].sum().to_dict(); L=net.load.groupby('bus')['p_mw'].sum(); Ldict=L.to_dict()
H=np.array([G.get(b,0.0)/S*B - Ldict.get(b,0.0) for b in buses])
D=np.array([G.get(b,0.0)/S - (1.0 if b==0 else 0.0) for b in buses])
alpha=A@H; beta=A@D
limits=pd.read_csv('limits.csv')['normal_mw'].values
flows=alpha[:,None]*h[None,:] + beta[:,None]*x[None,:]
absf=np.abs(flows)
print('flow max margin', np.max(absf-limits[:,None]))
print('binding branch', limits[np.argmax(absf-limits[:,None])])
# check each gen output in bounds
for gi,row in gens.iterrows():
    out = row.p_max_mw/S * (B*h + x)
    print('gen', row.gen_id, 'min', out.min(), 'max', out.max(), 'cap', row.p_max_mw)
    if out.min()<-1e-8 or out.max()>row.p_max_mw+1e-8: print('BAD')
# verify pp for hour with max flow
lidx = np.argmax(absf-limits[:,None])
tt = np.argmax(np.abs(flows[lidx])-limits[lidx])
print('binding', lidx, limits[lidx], tt+1, h[tt], x[tt], flows[lidx,tt])
# run pandapower for that hour to confirm line flow
from pandapower import create_empty_network
net0=pp.from_json('network.json')
def make_net(net0, ht, xval):
    net=create_empty_network(sn_mva=net0.sn_mva)
    for _,b in net0.bus.iterrows(): pp.create_bus(net, vn_kv=b.vn_kv, index=b.name)
    for _,l in net0.line.iterrows(): pp.create_line_from_parameters(net, from_bus=l.from_bus, to_bus=l.to_bus, length_km=l.length_km, r_ohm_per_km=l.r_ohm_per_km, x_ohm_per_km=l.x_ohm_per_km, c_nf_per_km=l.c_nf_per_km, max_i_ka=l.max_i_ka, index=l.name)
    for _,t in net0.trafo.iterrows(): pp.create_transformer_from_parameters(net, hv_bus=t.hv_bus, lv_bus=t.lv_bus, sn_mva=t.sn_mva, vn_hv_kv=t.vn_hv_kv, vn_lv_kv=t.vn_lv_kv, vk_percent=t.vk_percent, vkr_percent=t.vkr_percent, pfe_kw=t.pfe_kw, i0_percent=t.i0_percent, shift_degree=t.shift_degree, index=t.name)
    pp.create_ext_grid(net, bus=12, vm_pu=1.0)
    inj = H*ht + D*xval
    for idx,b in enumerate(buses):
        pi=inj[idx]
        if pi< -1e-12: pp.create_load(net, bus=b, p_mw=-pi, q_mvar=0)
        elif pi>1e-12: pp.create_sgen(net, bus=b, p_mw=pi, q_mvar=0)
    pp.rundcpp(net)
    return net
netv=make_net(net0, h[tt], x[tt])
flow_pp=np.concatenate([netv.res_line.p_from_mw.values, netv.res_trafo.p_hv_mw.values])
print('pp flow binding', flow_pp[lidx], 'slack', netv.res_ext_grid.p_mw.values)
print('max diff all', np.max(np.abs(flow_pp-(alpha*h[tt]+beta*x[tt]))))
