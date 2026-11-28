import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
buses = sorted(net.bus.index.tolist())
nb = len(buses)
bidx = {b:i for i,b in enumerate(buses)}

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
prof = pd.read_csv('load_profile.csv')

# base load per bus
load_b = np.zeros(nb)
for _,row in net.load.iterrows():
    load_b[bidx[int(row.bus)]] += row.p_mw*row.scaling
Ltot = load_b.sum()

G_b = np.zeros(nb)
for _,row in gens.iterrows():
    G_b[bidx[int(row.bus)]] += row.p_max_mw
Gtot = G_b.sum()
print('Ltot', Ltot, 'Gtot', Gtot)

# zero everything
net.load.p_mw = 0.0
net.gen.p_mw = 0.0
net.sgen.p_mw = 0.0

def flows_from_injection(p):
    # p: injection vector per bus (MW), sum should be 0; slack absorbs imbalance
    net.load.p_mw = 0.0
    # put injections as negative loads
    for i,b in enumerate(buses):
        if abs(p[i])>0:
            pp.create_load(net, bus=b, p_mw=-p[i])
    pp.rundcpp(net)
    f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    # remove created loads
    net.load = net.load.iloc[:17].copy()
    return f

# PTDF matrix M[k,b]: flow with +1 injection at b, -1 at slack bus 12
M = np.zeros((len(limits), nb))
slack = 12
for i,b in enumerate(buses):
    p = np.zeros(nb); p[i]=1.0; p[bidx[slack]]-=1.0
    M[:,i] = flows_from_injection(p)

# verify with random balanced injection
rng = np.random.default_rng(0)
p = rng.normal(size=nb)*100
p -= p.sum()/nb
f1 = flows_from_injection(p)
f2 = M @ p
print('PTDF verify max err:', np.abs(f1-f2).max())

np.save('M.npy', M); np.save('load_b.npy', load_b); np.save('G_b.npy', G_b)
print(M.shape)