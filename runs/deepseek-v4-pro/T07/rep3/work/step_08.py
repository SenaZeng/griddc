import pandapower as pp, pandas as pd, numpy as np, copy, os

net_base = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile['h'].to_numpy(dtype=float)
L0 = net_base.load[['bus','p_mw']].groupby('bus').sum()
C_bus = gen_df.groupby('bus')['p_max_mw'].sum()
n_bus = len(net_base.bus)
L = np.zeros(n_bus); L[L0.index.to_numpy()] = L0['p_mw'].to_numpy()
C = np.zeros(n_bus); C[C_bus.index.to_numpy()] = C_bus.to_numpy()
S_L = L.sum(); S_G = C.sum()
I_a = C*(S_L/S_G)-L
I_b = C/S_G - (np.arange(n_bus)==6).astype(float)

def compute_flows(inj):
    net = copy.deepcopy(net_base)
    # deactivate all loads, gens, sgens (keep ext_grid)
    net.load['in_service'] = False
    net.gen['in_service'] = False
    net.sgen['in_service'] = False
    # create new elements for nonzero injection
    for b in np.where(np.abs(inj) > 1e-9)[0]:
        val = inj[b]
        if val > 0:
            pp.create_sgen(net, b, p_mw=float(val), q_mvar=0.0, in_service=True)
        elif val < 0:
            pp.create_load(net, b, p_mw=float(-val), q_mvar=0.0, in_service=True)
    pp.rundcpp(net, check_connectivity=False)
    return (net.res_line['p_from_mw'].to_numpy(dtype=float).copy(),
            net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy(),
            net.res_ext_grid['p_mw'].to_numpy(dtype=float).copy())

line_a, trafo_a, ext_a = compute_flows(I_a)
line_b, trafo_b, ext_b = compute_flows(I_b)
print('ext_a', ext_a, 'ext_b', ext_b)
print('line_a', line_a)
print('line_b', line_b)
print('trafo_a', trafo_a)
print('trafo_b', trafo_b)
F_a = np.concatenate([line_a, trafo_a])
F_b = np.concatenate([line_b, trafo_b])
limits = lim_df['normal_mw'].to_numpy(dtype=float)
print('F_a', F_a)
print('F_b', F_b)
upper = S_G - h.max()*S_L
lower = 0.0
for a,b,Lim in zip(F_a,F_b,limits):
    for ht in h:
        if abs(b)<1e-9:
            if abs(a*ht)>Lim+1e-7:
                print('infeasible no P branch', a,ht,Lim)
            continue
        lo=(-Lim-a*ht)/b; hi=(Lim-a*ht)/b
        if lo>hi: lo,hi=hi,lo
        lower=max(lower,lo); upper=min(upper,hi)
print('lower',lower,'upper',upper)
bestP=upper
print('bestP', bestP)
# margins
margins = limits[:,None] - np.abs(F_a[:,None]*h[None,:] + F_b[:,None]*bestP)
min_margin=margins.min(axis=1)
for i,m in enumerate(min_margin):
    if m < 0.1:
        flows = F_a[i]*h + F_b[i]*bestP
        t=int(np.argmax(np.abs(flows)))
        print('binding', lim_df.branch_id.iloc[i], 'a',F_a[i],'b',F_b[i],'limit',limits[i],'flow',flows[t],'abs',abs(flows[t]),'h',h[t],'t',t+1,'margin',m)
print('min margin all', min_margin.min())
print('max upper from capacity', S_G - h.max()*S_L)
print('gen output at bestP for h max', (h.max()*S_L+bestP))
print('sum max gen', S_G)
