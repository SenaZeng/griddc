import pandapower as pp, numpy as np
def base_net():
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0; net.shunt['p_mw']=0.0
    return net
for i in range(24):
    net = base_net()
    net.sgen.loc[len(net.sgen)] = {'bus':i,'p_mw':1.0,'in_service':True,'name':'x','type':'x'}
    try:
        pp.rundcpp(net)
        f = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        print(i, np.isnan(f).sum(), np.nanmax(np.abs(f)), net.res_bus.vm_pu.isna().sum() if hasattr(net.res_bus,'vm_pu') else '')
    except Exception as e:
        print(i,'ERR',repr(e))
