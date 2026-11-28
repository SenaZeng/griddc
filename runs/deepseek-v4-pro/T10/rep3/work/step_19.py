import pandapower as pp
import numpy as np
import pandas as pd

# Load data
d=np.load('coeffs.npz'); C=d['C']; D=d['D']; normal=d['normal']; h=d['h']; L0=float(d['L0']); S=float(d['S'])
sol=np.load('lp_solution.npz'); P=float(sol['P']); x=sol['x']; T=int(sol['T'])
d_v=x[1:1+T]; r_v=x[1+T:1+2*T]
q = P - d_v + r_v

# Build net with csv generators
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
net.gen.drop(net.gen.index, inplace=True)
net.sgen.drop(net.sgen.index, inplace=True)
for _, row in gens.iterrows():
    pp.create_sgen(net, bus=int(row.bus), p_mw=0.0, name=str(row.gen_id), max_p_mw=float(row.p_max_mw), min_p_mw=0.0)
loads = net.load.p_mw.copy()

# choose hours: 0, 6364 (rigid binding h min), 123, and hour with q max
inds=[0, 6364, 123, int(np.argmax(q)), int(np.argmax(np.abs(flow:=C[:,None]*h[None,:]+D[:,None]*q[None,:]))//1) if False else 0]
# actually max flow index
flow_abs=np.abs(C[:,None]*h[None,:]+D[:,None]*q[None,:])
max_flat=np.argmax(flow_abs)
max_branch, max_t=np.unravel_index(max_flat, flow_abs.shape)
inds=[0,6364,123,int(np.argmax(q)), max_t]
print('sample inds', inds, 'h', h[inds], 'q', q[inds])

for t in inds:
    alpha=(h[t]*L0+q[t])/S
    # set sgens
    for _, row in gens.iterrows():
        idx = net.sgen[net.sgen.name==str(row.gen_id)].index[0]
        net.sgen.at[idx,'p_mw'] = float(row.p_max_mw)*alpha
    # set loads h_t * original loads; remove any dc load
    net.load['p_mw'] = h[t]*loads
    # remove existing dc load if any by recreating? We'll ensure no 'dc' load
    if 'dc' in net.load.columns:
        pass
    # There may be previously created dc loads from earlier? In this process no. Create one.
    # But net.load may have 'dc' from old? no, new net.
    # create load at bus 6 q
    dc_idx = pp.create_load(net, bus=6, p_mw=q[t], name='dc_check')
    pp.rundcpp(net, calculate_voltage_angles=True, init='flat')
    actual=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    pred=C*h[t]+D*q[t]
    print('t',t,'h',h[t],'q',q[t])
    print(' max diff pred vs pandapower', np.max(np.abs(actual-pred)))
    print(' max abs actual', np.max(np.abs(actual)), 'max limit', normal.max())
    viol=np.abs(actual)-normal
    print(' max violation', viol.max())
    if viol.max()>1e-6:
        b=np.argmax(viol); print(' viol branch', b, limits.branch_id.iloc[b], actual[b], normal[b])
    print(' alpha',alpha, '<=1', alpha<=1+1e-9)
    # remove dc load
    net.load.drop(dc_idx, inplace=True)
