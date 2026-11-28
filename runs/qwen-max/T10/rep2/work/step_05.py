import pandapower as pp, pandas as pd, numpy as np

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
prof = pd.read_csv('load_profile.csv')
h = prof['h'].values; T = len(h)
net0 = pp.from_json('network.json')
nb = len(net0.bus); nl = len(limits)

def branch_flow(net):
    f = []
    for bid in limits.branch_id:
        typ, idx = bid.split('_'); idx = int(idx)
        f.append(net.res_line.loc[idx,'p_from_mw'] if typ=='line' else net.res_trafo.loc[idx,'p_hv_mw'])
    return np.array(f)

pmax = gens.p_max_mw.values
alpha = np.zeros(nb)
for b, pm in zip(gens.bus.values, pmax): alpha[b] += pm/pmax.sum()
load_bus = np.zeros(nb)
for b,p in zip(net0.load.bus.values, net0.load.p_mw.values): load_bus[b]+=p
L1 = load_bus.sum()

# PTDF
net = pp.from_json('network.json')
net.load.p_mw = 0.0; net.gen.p_mw = 0.0; net.sgen.p_mw = 0.0
tmp = pp.create_load(net, bus=0, p_mw=1.0)
PTDF = np.zeros((nl, nb))
for k in range(nb):
    net.load.at[tmp,'bus'] = k
    pp.rundcpp(net)
    PTDF[:,k] = -branch_flow(net)

inj_h1 = alpha*L1 - load_bus
inj_x = alpha.copy(); inj_x[6] -= 1.0
A = PTDF @ inj_h1; B = PTDF @ inj_x

# verify
rng = np.random.default_rng(0)
maxerr = 0; maxslack = 0
for trial in range(12):
    hh = rng.uniform(0.3,1.0); x = rng.uniform(0,400)
    net = pp.from_json('network.json')
    net.load.p_mw = net.load.p_mw.values*hh
    net.gen.p_mw = 0.0; net.sgen.p_mw = 0.0
    pp.create_load(net, bus=6, p_mw=x)
    for b in range(nb):
        if alpha[b] != 0: pp.create_sgen(net, bus=b, p_mw=alpha[b]*(L1*hh+x))
    pp.rundcpp(net)
    f = branch_flow(net)
    maxerr = max(maxerr, np.abs(f-(hh*A+x*B)).max())
    maxslack = max(maxslack, abs(net.res_ext_grid.p_mw.values[0]))
print('max flow err', maxerr, 'max slack p', maxslack)

np.savez('model.npz', A=A, B=B, h=h, F=limits.normal_mw.values, L1=L1)

F = limits.normal_mw.values
# per-hour bounds on x
Xhi = np.full(T, np.inf); Xlo = np.full(T, -np.inf)
bad = []
for l in range(nl):
    a = h*A[l]; b = B[l]; Fl = F[l]
    if abs(b) < 1e-12:
        if np.any(np.abs(a) > Fl + 1e-9): bad.append(l)
        continue
    if b > 0:
        Xhi = np.minimum(Xhi, (Fl-a)/b)
        Xlo = np.maximum(Xlo, (-Fl-a)/b)
    else:
        Xhi = np.minimum(Xhi, (Fl+a)/(-b))
        Xlo = np.maximum(Xlo, (Fl-a)/b)
Xlo = np.maximum(Xlo, 0.0)
print('branches infeasible at x=0:', bad)
print('min Xhi', Xhi.min(), 'at hour', Xhi.argmin()+1, 'max Xlo', Xlo.max(), 'at hour', Xlo.argmax()+1)
print('any Xhi<Xlo:', np.any(Xhi < Xlo))
rigid = Xhi.min()
print('rigid P =', rigid, 'check rigid >= max Xlo:', rigid >= Xlo.max())
np.savez('bounds.npz', Xhi=Xhi, Xlo=Xlo, rigid=rigid)