import numpy as np, pandas as pd, pandapower as pp, pickle
net=pp.from_json('network.json')
print('switch' , len(net.switch) if 'switch' in net else None)
if len(net.switch): print(net.switch)
print(net.bus[['vn_kv','in_service','type']] if 'type' in net.bus else net.bus.columns.tolist())
print(net.shunt)
print(net.load[['bus','p_mw']].to_string())
# test single injection
M=pickle.load(open('model.pkl','rb')); PTDF0=M['PTDF0']
net2=pp.from_json('network.json')
net2.load['p_mw']=0; net2.sgen['p_mw']=0; net2.gen['p_mw']=0
pp.create_sgen(net2, 5, p_mw=100.0)
pp.create_load(net2, 8, p_mw=100.0)
pp.rundcpp(net2)
sim=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
e=np.zeros(24); e[5]=100; e[8]=-100
print(np.max(np.abs(sim-PTDF0@e)))
print(pd.DataFrame({'sim':sim,'mod':PTDF0@e}).to_string())