import pandapower as pp, numpy as np
net = pp.from_json('network.json')
net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
pp.rundcpp(net)
f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print(np.isnan(f).sum(), np.abs(f).max() if np.isnan(f).sum()==0 else None)
print(net._ppc['success'])
# now add sgen row
net2 = pp.from_json('network.json')
net2.load['p_mw']=0.0; net2.gen['p_mw']=0.0; net2.sgen['p_mw']=0.0
net2.sgen.loc[len(net2.sgen)] = {'bus':0,'p_mw':1.0,'in_service':True,'name':'x','type':'x'}
print(net2.sgen.tail(3))
pp.rundcpp(net2)
f = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print(np.isnan(f).sum(), net2._ppc['success'] if 'success' in net2._ppc else '')
