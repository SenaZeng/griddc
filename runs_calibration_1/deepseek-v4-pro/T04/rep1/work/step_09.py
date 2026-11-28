import pandapower as pp, time, numpy as np

def clean_net(outage=None):
    net=pp.from_json('network.json')
    net.load['p_mw']=0.0; net.load['q_mvar']=0.0
    net.sgen['p_mw']=0.0; net.sgen['q_mvar']=0.0
    net.gen['p_mw']=0.0
    net.ext_grid['p_mw']=0.0
    if outage is not None:
        typ, idx=outage
        if typ=='line': net.line.loc[idx,'in_service']=False
        else: net.trafo.loc[idx,'in_service']=False
    return net

def compute_ptdf(outage=None):
    slack=int(clean_net(outage).ext_grid.bus.iloc[0])
    n_bus=24; n_br=38
    PTDF=np.zeros((n_br,n_bus))
    for i in range(n_bus):
        if i==slack:
            continue
        net=clean_net(outage)
        pp.create_sgen(net, i, p_mw=1.0, q_mvar=0.0, name='ptdf', in_service=True)
        pp.rundcpp(net, check_connectivity=False, init='flat')
        PTDF[:33,i]=net.res_line['p_from_mw'].values
        PTDF[33:,i]=net.res_trafo['p_hv_mw'].values
    return PTDF, slack

t=time.time()
PTDF, slack=compute_ptdf()
print('time', time.time()-t, 'slack', slack)
print(PTDF[:3,:])
# compare if PTDF for bus 0 row0 0.437
print(PTDF[0,0])