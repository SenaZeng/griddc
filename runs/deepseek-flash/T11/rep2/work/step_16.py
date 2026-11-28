import numpy as np, pandas as pd, pandapower as pp, pickle
M=pickle.load(open('model.pkl','rb')); PTDF0=M['PTDF0']; nb=M['nb']
rng=np.random.default_rng(0)
pinj=rng.normal(size=nb); pinj-=pinj.mean()
net2=pp.from_json('network.json')
net2.load['p_mw']=0; net2.sgen['p_mw']=0; net2.gen['p_mw']=0; net2.ext_grid['vm_pu']=1.02
for i in range(nb): pp.create_sgen(net2, i, p_mw=-pinj[i])
pp.rundcpp(net2)
sim=np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
mod=PTDF0@pinj
df=pd.DataFrame({'sim':sim,'mod':mod,'diff':sim+mod})
print(df.to_string())
print(net2.res_bus.p_mw.values)