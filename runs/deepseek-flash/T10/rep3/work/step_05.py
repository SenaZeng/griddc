import pandapower as pp, pandas as pd, numpy as np, json
np.set_printoptions(precision=6, suppress=True)

net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
base_load = net0.load.p_mw.values.copy()
Lsum = base_load.sum()
GT = gen.p_max_mw.sum()

# map generators to pandapower elements
cap = {}
for _, r in gen.iterrows():
    cap[r.gen_id] = r.p_max_mw

def run(h, x):
    net = pp.from_json('network.json')
    net.load['p_mw'] = h*base_load
    # data center at bus 6
    net.load.loc[len(net.load)-1+0]  # noop
    # add DC load as extra load element at bus 6
    S = h*Lsum + x
    ratio = S/GT
    for i in net.gen.index:
        net.gen.at[i,'p_mw'] = cap['gen_%d'%i]*ratio if ('gen_%d'%i) in cap else 0.0
    for i in net.sgen.index:
        net.sgen.at[i,'p_mw'] = cap['sgen_%d'%i]*ratio
    # ext grid
    # add dc load
    pp.create_load(net, bus=6, p_mw=x, q_mvar=0.0)
    pp.runpp(net, dc=True, calculate_voltage_angles=True) if False else None
    pp.rundcpp(net, trafo_model='t', check_connectivity=True)
    fl = np.concatenate([net.res_line.p_mw.values, net.res_trafo.p_mw.values])
    return net, fl

net, f1 = run(1.0, 0.0)
print('ext p', net.res_ext_grid.p_mw.values, 197*Lsum/GT)
print('f1 len', len(f1))
_, f2 = run(0.0, 1.0)
_, f3 = run(0.7, 55.0)
f3pred = 0.7*f1 + 55*f2
print('max dev', np.abs(f3-f3pred).max())
np.save('f1.npy', f1); np.save('f2.npy', f2)
print(net.res_line[['p_mw']].head())
print('sum res gen', net.res_gen.p_mw.sum() if hasattr(net,'res_gen') else None)