import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
base_total=float(net.load.p_mw.sum()); total_max=float(gens.p_max_mw.sum())
base_loads=net.load.p_mw.copy()
def set_case(net,h,q):
    S=h*base_total+q; alpha=S/total_max
    net.gen.p_mw=net.gen.max_p_mw*alpha
    net.sgen.p_mw=net.sgen.max_p_mw*alpha
    net.load.p_mw=base_loads*h
    mask=net.load.bus==6
    if mask.any(): net.load.loc[mask,'p_mw']+=q/mask.sum()
set_case(net,1.0,0.0)
pp.rundcpp(net, trafo_model='t', calculate_voltage_angles=True)
f_t=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
f_pi=np.r_[net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]
print('diff max', np.abs(f_t-f_pi).max())
print('first trafo t', net.res_trafo.p_hv_mw.values)
print('first trafo pi', net.res_trafo.p_hv_mw.values if False else '')
# recompute pi separately? done in same net; print f_t trafo and f_pi trafo
print('trafo t', f_t[33:])
print('trafo pi', f_pi[33:])
