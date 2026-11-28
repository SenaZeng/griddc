import pandapower as pp, copy
import pandas as pd

def make_clean_net(outage=None):
    net=pp.from_json('network.json')
    # zero all injections
    net.load['p_mw']=0.0
    net.load['q_mvar']=0.0
    net.sgen['p_mw']=0.0
    net.sgen['q_mvar']=0.0
    net.gen['p_mw']=0.0
    # gen min maybe set 0 to avoid? rundcpp doesn't care min.
    if net.ext_grid.empty:
        pass
    net.ext_grid['p_mw']=0.0
    if outage is not None:
        typ, idx=outage
        if typ=='line':
            net.line.loc[idx,'in_service']=False
        else:
            net.trafo.loc[idx,'in_service']=False
    return net

net=make_clean_net()
# add one sgen at bus 0 with 1 MW
# avoid using existing sgen rows; use create_sgen? simpler append
pp.create_sgen(net, 0, p_mw=1.0, q_mvar=0.0, name='ptdf_sgen', in_service=True)
pp.rundcpp(net, check_connectivity=False)
print(net.res_ext_grid)
print(net.res_bus[['p_mw']])
print(net.res_line[['p_from_mw']].head())
print(net.res_trafo[['p_hv_mw']].head())