import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values
T = len(h)

nb = len(net.bus)
base_load = np.zeros(nb)
for _, r in net.load.iterrows():
    if r.in_service:
        base_load[int(r.bus)] += r.p_mw * r.scaling
S = base_load.sum()
Gtot = gens.p_max_mw.sum()
Gb = np.zeros(nb)
for _, r in gens.iterrows():
    Gb[int(r.bus)] += r.p_max_mw
print('S=', S, 'Gtot=', Gtot)

# prepare net: zero all gen/sgen, replace loads by net-injection loads
net.sgen['p_mw'] = 0.0
net.gen['p_mw'] = 0.0
net.load = net.load.iloc[0:0]  # clear loads
for b in range(nb):
    pp.create_load(net, bus=b, p_mw=0.0)

def flows(hv, p):
    total = hv*S + p
    inj = Gb/Gtot*total - hv*base_load
    inj[22] -= p
    net.load['p_mw'] = -inj
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    slack = net.res_ext_grid.p_mw.values[0]
    return f, slack

# branch order check
branches = [('line', int(bid.split('_')[1])) if bid.startswith('line') else ('trafo', int(bid.split('_')[1])) for bid in lim.branch_id]
assert all(net.line.loc[i,'from_bus']==row.from_bus and net.line.loc[i,'to_bus']==row.to_bus for (_,i),row in zip([b for b in branches if b[0]=='line'], lim[lim.branch_id.str.startswith('line')].itertuples()))
a, s1 = flows(1.0, 0.0)
b, s2 = flows(0.0, 1.0)
print('slack:', s1, s2)
# verify linearity
import numpy.random as rnd
hv, p = 0.8, 123.4
f, s3 = flows(hv, p)
print('lin err:', np.max(np.abs(f - (hv*a + p*b))), 'slack', s3)

L = lim.normal_mw.values
lo = np.full(T, 0.0); hi = np.full(T, np.inf)
for t in range(T):
    for i in range(len(L)):
        A, B, Li = h[t]*a[i], b[i], L[i]
        if abs(B) < 1e-12:
            if abs(A) > Li + 1e-9:
                print('infeasible branch', lim.branch_id[i], 'hour', t+1)
        else:
            u1 = (Li - A)/B; u2 = (-Li - A)/B
            lo[t] = max(lo[t], min(u1,u2)); hi[t] = min(hi[t], max(u1,u2))
print('lo:', lo)
print('hi:', hi)
rigid = min(hi)
print('rigid feasible:', rigid >= max(lo), 'rigid P =', rigid)
np.savez('model.npz', a=a, b=b, h=h, lo=lo, hi=hi, L=L)