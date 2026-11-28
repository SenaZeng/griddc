import pandapower as pp, numpy as np, pandas as pd, copy
net = pp.from_json('network.json'); H = np.load('H.npy')
buses=list(net.bus.index); bidx={b:i for i,b in enumerate(buses)}
def flows_from_H(inj):
    return H@inj
# test: gen 5 MW at bus 6, load 5 at bus 20
n = copy.deepcopy(net)
n.load['p_mw']=0.0; n.load['q_mvar']=0.0
n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.sgen['q_mvar']=0.0
n.gen.loc[n.gen.index[2],'p_mw']=5.0   # gen bus 6
n.load.loc[len(n.load)]=dict(name=None,bus=20,p_mw=5.0,q_mvar=0.0,const_z_percent=0,const_i_percent=0,scaling=1.0,in_service=True,type=None,controllable=False)
pp.rundcpp(n)
f_pp = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
inj=np.zeros(24); inj[bidx[6]]+=5; inj[bidx[20]]-=5
f_h = H@inj
print(np.abs(f_pp-f_h).max())
print(f_pp[:6], f_h[:6])
print(n.res_ext_grid.p_mw.values)
