import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
p = np.array([20.0,20.0,83.7185,0.0,12.0,155.0,400.0,400.0,50.0,155.0,20.0,76.0,76.0,20.0,76.0,76.0,100.0,100.0,197.0,197.0,12.0,12.0,12.0,12.0,155.0,50.0,50.0,50.0,50.0,50.0,155.0,350.0,197.0])
dc=414.7435
print('sum', p.sum(), 'need', 2973.975+dc)
net.gen['p_mw']=p[:10]; net.sgen['p_mw']=p[10:32]; net.ext_grid['p_mw']=p[32]
pp.create_load(net, 8, p_mw=dc)
pp.rundcpp(net)
fl=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
r = np.abs(fl)/lim.normal_mw.values
print('max ratio', r.max(), lim.branch_id[r.argmax()])
print('line9 flow - limit =', repr(fl[9]-153.281))
print('ratios sorted', np.sort(r)[-6:])
print(np.abs(fl)-lim.normal_mw.values)
