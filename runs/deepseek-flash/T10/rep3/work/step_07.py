import pandapower as pp, pandas as pd, numpy as np
net0 = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
base_load = net0.load.p_mw.values.copy()
Lsum = base_load.sum(); GT = gen.p_max_mw.sum()
cap = dict(zip(gen.gen_id, gen.p_max_mw))

def run(h, x):
    net = pp.from_json('network.json')
    net.load['p_mw'] = h*base_load
    S = h*Lsum + x
    ratio = S/GT
    for i in net.gen.index:
        net.gen.at[i,'p_mw'] = cap['gen_%d'%i]*ratio
    for i in net.sgen.index:
        net.sgen.at[i,'p_mw'] = cap['sgen_%d'%i]*ratio
    pp.create_load(net, bus=6, p_mw=x, q_mvar=0.0)
    pp.rundcpp(net, trafo_model='t')
    fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return net, fl

net, f1 = run(1.0, 0.0)
print('ext p', net.res_ext_grid.p_mw.values, 197*Lsum/GT)
_, f2 = run(0.0, 1.0)
_, f3 = run(0.7, 55.0)
print('max dev', np.abs(f3-(0.7*f1+55*f2)).max())
_, f4 = run(0.5, -30.0)
print('max dev2', np.abs(f4-(0.5*f1-30*f2)).max())
np.save('f1.npy', f1); np.save('f2.npy', f2)
lim = pd.read_csv('limits.csv')
print(lim.shape, lim.branch_id.values)
print('f1 range', f1.min(), f1.max())
print('f2 range', f2.min(), f2.max())
print(pd.DataFrame({'a':f1,'b':f2,'lim':lim.normal_mw.values}))