import pandapower as pp, numpy as np, pandas as pd, json
net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv')['h'].values
print("sum pmax", gen.p_max_mw.sum(), "n", len(gen))
L = net.load.p_mw.sum()
print("L", L)

branch_names = [f"line_{i}" for i in range(len(net.line))] + [f"trafo_{i}" for i in range(len(net.trafo))]
print(branch_names == list(lim.branch_id))

def run(injections_by_bus, loads_by_bus):
    n = pp.from_json('network.json')
    n.load['scaling'] = 0.0
    n.sgen['p_mw'] = 0.0
    n.gen['p_mw'] = 0.0
    # add sgens as injection elements
    buses = list(injections_by_bus.keys())
    pp.create_sgens(n, buses, p_mw=[injections_by_bus[b] for b in buses], in_service=True)
    # loads
    lb = [b for b in loads_by_bus]
    pp.create_loads(n, lb, p_mw=[loads_by_bus[b] for b in lb], in_service=True)
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return f

# injections for A: gen pmax by bus
inj = pd.Series(gen.p_max_mw.values, index=gen.bus.values).groupby(level=0).sum().to_dict()
A = run(inj, {})
B = run({}, dict(zip(net.load.bus.values, net.load.p_mw.values)))
print("A", np.round(A,3))
print("B", np.round(B,3))
print("sum A (should ~ 0 slack)", A.sum(), "bus check")
PT = gen.p_max_mw.sum()
# verify: real case at h=1, P=500 -> compare with direct run
test_inj = {b: PT_val for b,PT_val in inj.items()}
S = (L+500)/PT
ti = {b: v*S for b,v in inj.items()}
ti[22] = ti.get(22,0)+500
direct = run(ti, dict(zip(net.load.bus.values, net.load.p_mw.values)))
pred = S*A + 1.0*B
print("max diff", np.abs(direct-pred).max())
np.save('A.npy',A); np.save('B.npy',B)
