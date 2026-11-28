import pandapower as pp, pandas as pd, numpy as np, copy, time

net_base = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile['h'].to_numpy(dtype=float)
L0 = net_base.load[['bus','p_mw']].groupby('bus').sum()
C_bus = gen_df.groupby('bus')['p_max_mw'].sum()
n_bus=len(net_base.bus)
L=np.zeros(n_bus); L[L0.index.to_numpy()]=L0['p_mw'].to_numpy()
C=np.zeros(n_bus); C[C_bus.index.to_numpy()]=C_bus.to_numpy()
S_L=L.sum(); S_G=C.sum()
limits=lim_df['normal_mw'].to_numpy(dtype=float)

def direct_check(P):
    max_viol=0.0; worst=None
    ext_max=0.0
    for t,ht in enumerate(h):
        net=copy.deepcopy(net_base)
        factor=(ht*S_L + P)/S_G
        for idx,row in net.load.iterrows():
            bus=row['bus']
            p=L[bus]*ht + (P if bus==6 else 0.0)
            net.load.at[idx,'p_mw']=p
            net.load.at[idx,'q_mvar']=0.0
        net.gen['p_mw'] = net.gen['max_p_mw'] * factor
        net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
        pp.create_sgen(net, 12, p_mw=197.0*factor, q_mvar=0.0, max_p_mw=197.0, min_p_mw=0.0, in_service=True)
        pp.rundcpp(net, check_connectivity=False)
        line_flows = net.res_line['p_from_mw'].to_numpy(dtype=float)
        trafo_flows = net.res_trafo['p_hv_mw'].to_numpy(dtype=float)
        flows = np.concatenate([line_flows, trafo_flows])
        viol = np.max(np.abs(flows) - limits)
        if viol > max_viol:
            max_viol=viol; worst=(t+1, ht, int(np.argmax(np.abs(flows)-limits)), flows[np.argmax(np.abs(flows)-limits)])
        ext_max=max(ext_max, float(np.max(np.abs(net.res_ext_grid['p_mw'].to_numpy()))))
    return max_viol, worst, ext_max

for P in [232.4398792270531, 232.4398792270531+0.0001]:
    t0=time.time(); max_viol, worst, ext=direct_check(P); print('P',repr(P),'max_viol',max_viol,'worst',worst,'ext_max',ext,'time',time.time()-t0)
