import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
print(net0.shunt.p_mw.values, net0.load.bus.tolist())
h = 1.0
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_sum = gens.p_max_mw.sum()
load0 = net0.load.p_mw.values.copy()
L = h*load0.sum()
print("L", L)

def solve(x):
    net = pp.from_json('network.json')
    net.load['p_mw'] = h*net.load.p_mw.values
    # dispatch
    fac = (L + x)/Pmax_sum
    for _, r in gens.iterrows():
        gid = r.gen_id
        p = r.p_max_mw*fac
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        else:
            # ext_grid: slack; leave, but record expected
            pass
    pp.rundcpp(net, trafo_model='pi', check_connectivity=False)
    flows = {}
    res_l = net.res_line.p_from_mw.values
    for i in range(len(net.line)):
        flows[f'line_{i}'] = res_l[i]
    res_t = net.res_trafo.p_hv_mw.values
    for i in range(len(net.trafo)):
        flows[f'trafo_{i}'] = res_t[i]
    return flows, net

f0, net0s = solve(0.0)
f1, net1s = solve(1.0)
print("ext_grid at x=0:", net0s.res_ext_grid.p_mw.values, "expected", 197*(L+0)/Pmax_sum)
print("ext_grid at x=1:", net1s.res_ext_grid.p_mw.values, "expected", 197*(L+1)/Pmax_sum)
print("loads total", net0s.load.p_mw.sum())
for k in f0:
    print(k, round(f0[k],4), round(f1[k]-f0[k],6))
