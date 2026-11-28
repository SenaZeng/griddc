import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0; net.ext_grid['p_mw']=0.0
nb = len(net.bus)
A = np.zeros((38, nb))
for b in range(nb):
    idx = pp.create_sgen(net, b, p_mw=1.0)
    pp.rundcpp(net)
    fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    A[:,b] = fl
    net.sgen.drop(idx, inplace=True)
    net.sgen.reset_index(drop=True, inplace=True)
np.save('A.npy', A)
np.set_printoptions(precision=3, suppress=True, linewidth=200)
print(A[:,12])  # slack column, should be ~0
print(A[:,8])
print('antisym check', A[:,8]+A[:,12] if False else '')
