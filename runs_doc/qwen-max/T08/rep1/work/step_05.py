import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
base_load = net0.load.p_mw.values.copy()
load_bus = net0.load.bus.values.copy()
C = gens.p_max_mw.sum()
T = 24
DC_BUS = 22

# map gen rows to element tables
def set_dispatch(net, total):
    for i, row in gens.iterrows():
        gid = row.gen_id; p = row.p_max_mw / C * total
        if gid.startswith('sgen'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('gen'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        # ext_grid is slack; balance ensures its injection = share

def flows(net):
    f = []
    for bid in lim.branch_id:
        typ, idx = bid.split('_'); idx = int(idx)
        if typ == 'line':
            f.append(net.res_line.at[idx, 'p_from_mw'])
        else:
            f.append(net.res_trafo.at[idx, 'p_hv_mw'])
    return np.array(f)

F = lim.normal_mw.values
A = np.zeros((T, len(lim)))
B = np.zeros((T, len(lim)))
Ltot = np.zeros(T)
for t in range(T):
    lam = prof.h.values[t]
    Lt = lam * base_load.sum()
    Ltot[t] = Lt
    for p, store in [(0.0, A), (1.0, B)]:
        net = pp.from_json('network.json')
        net.load.p_mw = base_load * lam
        if p > 0:
            pp.create_load(net, bus=DC_BUS, p_mw=p)
        set_dispatch(net, Lt + p)
        pp.rundcpp(net)
        # check ext_grid injection equals its share
        eg_share = gens.loc[gens.gen_id=='ext_grid_0','p_max_mw'].values[0]/C*(Lt+p)
        assert abs(net.res_ext_grid.at[0,'p_mw'] - eg_share) < 1e-6, (t,p,net.res_ext_grid.at[0,'p_mw'], eg_share)
        store[t] = flows(net)
B = B - A
# sensitivity should be constant across hours
print('B variation across hours:', np.abs(B - B[0]).max())
b = B[0]

lo = np.zeros(T); hi = np.full(T, np.inf)
for t in range(T):
    l, h = 0.0, C - Ltot[t]   # p>=0 and total gen <= total cap
    for k in range(len(lim)):
        a, bk, fk = A[t,k], b[k], F[k]
        if abs(bk) < 1e-12:
            if abs(a) > fk + 1e-9:
                l = np.inf  # infeasible hour regardless of p
        else:
            x1, x2 = (-fk - a)/bk, (fk - a)/bk
            lo_k, hi_k = min(x1,x2), max(x1,x2)
            l = max(l, lo_k); h = min(h, hi_k)
    lo[t] = l; hi[t] = h
print('hour  Ltot   lo      hi')
for t in range(T):
    print(f'{t+1:3d} {Ltot[t]:8.2f} {lo[t]:8.3f} {hi[t]:10.3f}')
np.savez('bounds.npz', lo=lo, hi=hi, A=A, b=b, Ltot=Ltot)
print('rigid candidate:', hi.min(), 'max lo:', lo.max())