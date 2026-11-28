import pandapower as pp, pandas as pd, numpy as np, copy, json, os

# Load data
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile['h'].to_numpy(dtype=float)
T = len(h)

# total load at h=1
load0 = net.load.p_mw.to_numpy(dtype=float)
load_bus0 = net.load[['bus','p_mw']].groupby('bus').sum()
# We'll build per bus load0 all buses
bus_idx = net.bus.index.to_numpy()
L0 = np.zeros(len(net.bus))
L0[load_bus0.index.to_numpy()] = load_bus0['p_mw'].to_numpy()
S_L = L0.sum()

# total generation capacity per bus from generators.csv (including ext_grid)
C_bus = gen_df.groupby('bus')['p_max_mw'].sum()
C = np.zeros(len(net.bus))
C[C_bus.index.to_numpy()] = C_bus.to_numpy()
S_G = C.sum()

print('S_L', S_L, 'S_G', S_G, 'max h', h.max(), 'max bg load', h.max()*S_L)
print('C per bus nonzero', list(zip(np.where(C>0)[0], C[C>0])))
print('L0 per bus', list(zip(np.where(L0>0)[0], L0[L0>0])))
print('net load buses', net.load.bus.to_numpy())

I_a = C * (S_L / S_G) - L0
I_b = C / S_G - (np.arange(len(net.bus)) == 6).astype(float)
print('sum I_a', I_a.sum(), 'sum I_b', I_b.sum())
print('I_a nonzero', list(zip(np.where(np.abs(I_a)>1e-9)[0], I_a[np.abs(I_a)>1e-9])))
print('I_b nonzero', list(zip(np.where(np.abs(I_b)>1e-9)[0], I_b[np.abs(I_b)>1e-9])))

def compute_flows(inj, net_base=None):
    """Return dict with line p_from_mw and trafo p_hv_mw for net injection vector inj (positive injection)."""
    if net_base is None:
        net = pp.from_json('network.json')
    else:
        net = copy.deepcopy(net_base)
    # Clear all existing loads, gens, sgens (set p_mw=0) and also in_service? set in_service true
    net.load['p_mw'] = 0.0
    net.load['q_mvar'] = 0.0
    net.gen['p_mw'] = 0.0
    net.gen['in_service'] = True
    net.sgen['p_mw'] = 0.0
    net.sgen['in_service'] = True
    # remove all loads/gen/sgen not used? Easier create new in addition; but existing zero elements remain and may still influence? zero p no effect. However ext_grid remains.
    # For each bus with injection != 0, create load (if inj<0) or gen (if inj>0)
    for b in np.where(np.abs(inj) > 1e-9)[0]:
        val = inj[b]
        if val > 0:
            pp.create_gen(net, b, p_mw=float(val), max_p_mw=float(val)+1, min_p_mw=0.0, in_service=True)
        elif val < 0:
            pp.create_load(net, b, p_mw=float(-val), q_mvar=0.0, in_service=True)
    pp.rundcpp(net, check_connectivity=False)
    # Extract flows
    line_flows = net.res_line['p_from_mw'].to_numpy(dtype=float).copy()
    trafo_flows = net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy()
    # combine in limits order
    # Return arrays for line and trafo separately
    return line_flows, trafo_flows, net.res_ext_grid['p_mw'].to_numpy().copy()

line_a, trafo_a, ext_a = compute_flows(I_a)
line_b, trafo_b, ext_b = compute_flows(I_b)
print('ext_a', ext_a, 'ext_b', ext_b)
print('line_a first', line_a[:12])
print('line_b first', line_b[:12])
print('trafo_a', trafo_a)
print('trafo_b', trafo_b)

# Compute limit bounds
# limits order: first 33 lines line_0..line_32, then 5 trafos trafo_0..trafo_4
F_a = np.concatenate([line_a, trafo_a])
F_b = np.concatenate([line_b, trafo_b])
limits = lim_df['normal_mw'].to_numpy(dtype=float)
print('F_a shape', F_a.shape, 'F_b shape', F_b.shape)

# interval for P>=0 and capacity: P <= S_G - h*S_L for all h => min(S_G - h*S_L)
capacity_upper = S_G - h.max()*S_L
print('capacity upper due max bg', capacity_upper)

upper = capacity_upper
lower = 0.0
# constraints |h*F_a + P*F_b| <= L for all t
violating_details=[]
for i, (a,b,L) in enumerate(zip(F_a,F_b,limits)):
    for ht in h:
        val0 = a*ht
        if abs(b) < 1e-9:
            if abs(val0) > L + 1e-7:
                violating_details.append((i,ht,val0,b,L))
                print('base violate no P', i, ht, val0, L)
            continue
        # allowed interval for P
        lb = (-L - val0)/b
        ub = (L - val0)/b
        if lb > ub:
            lo, hi = ub, lb
        else:
            lo, hi = lb, ub
        lower = max(lower, lo)
        upper = min(upper, hi)
        if lo > upper + 1e-7 or hi < lower - 1e-7:
            pass
print('bounds lower', lower, 'upper', upper)
print('P max interval', upper)
# identify limiting constraints at upper for all h
if upper < np.inf:
    bestP = upper
    print('bestP', bestP)
    # margins
    margins = limits - np.abs(F_a[:,None]*h[None,:] + F_b[:,None]*bestP)
    min_margin = margins.min(axis=1)
    print('min margins per branch', list(zip(lim_df.branch_id, np.round(min_margin,3))))
    print('branches with min margin <0.1')
    for i,m in enumerate(min_margin):
        if m < 0.1:
            # find h min
            t = int(np.argmin(np.abs(F_a[i]*h + F_b[i]*bestP)))
            print(lim_df.branch_id.iloc[i], 'F_a',F_a[i],'F_b',F_b[i],'limit',limits[i],'flow',F_a[i]*h[t]+F_b[i]*bestP,'h',h[t],'t',t+1,'margin',m)
