import pandapower as pp, pandas as pd, numpy as np, copy

net_base = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
profile = pd.read_csv('load_profile.csv')
h = profile['h'].to_numpy(dtype=float)
L0 = net_base.load[['bus','p_mw']].groupby('bus').sum()
C_bus = gen_df.groupby('bus')['p_max_mw'].sum()
n_bus=len(net_base.bus)
L=np.zeros(n_bus); L[L0.index.to_numpy()]=L0['p_mw'].to_numpy()
C=np.zeros(n_bus); C[C_bus.index.to_numpy()]=C_bus.to_numpy()
S_L=L.sum(); S_G=C.sum()

def direct_flows(ht, P):
    net=copy.deepcopy(net_base)
    factor=(ht*S_L + P)/S_G
    # set loads
    for idx,row in net.load.iterrows():
        bus=row['bus']
        p=L[bus]*ht + (P if bus==6 else 0.0)
        net.load.at[idx,'p_mw']=p
        net.load.at[idx,'q_mvar']=0.0
    # set gens/sgens by max_p_mw*factor
    net.gen['p_mw'] = net.gen['max_p_mw'] * factor
    net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
    # add ext_grid_0 as sgen at bus12 capacity 197
    pp.create_sgen(net, 12, p_mw=197.0*factor, q_mvar=0.0, max_p_mw=197.0, min_p_mw=0.0, in_service=True)
    pp.rundcpp(net, check_connectivity=False)
    return (net.res_line['p_from_mw'].to_numpy(dtype=float).copy(),
            net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy(),
            net.res_ext_grid['p_mw'].to_numpy(dtype=float).copy())

def injection_flows(inj):
    net=copy.deepcopy(net_base)
    net.load['in_service']=False; net.gen['in_service']=False; net.sgen['in_service']=False
    for b in np.where(np.abs(inj)>1e-9)[0]:
        val=inj[b]
        if val>0: pp.create_sgen(net,b,p_mw=float(val),q_mvar=0.0,in_service=True)
        else: pp.create_load(net,b,p_mw=float(-val),q_mvar=0.0,in_service=True)
    pp.rundcpp(net, check_connectivity=False)
    return net.res_line['p_from_mw'].to_numpy(dtype=float).copy(), net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy(), net.res_ext_grid['p_mw'].to_numpy().copy()

# compute F_a F_b from previous? recompute
I_a=C*(S_L/S_G)-L
I_b=C/S_G-(np.arange(n_bus)==6).astype(float)
la,ta,_=injection_flows(I_a); lb,tb,_=injection_flows(I_b)
Fa=np.concatenate([la,ta]); Fb=np.concatenate([lb,tb])
for P in [0.0, 100.0, 232.4398792270531]:
    for ht in [0.48, 0.6231, 1.0]:
        dl,dt,de=direct_flows(ht,P)
        pred_l=la+lb*P*0? Wait injection_flows returns F_a and F_b separately but flow = h*F_a + P*F_b
        # Actually la,ta from I_a; lb,tb from I_b
        pred_line = la*ht + lb*P
        pred_trafo = ta*ht + tb*P
        max_line_err=np.max(np.abs(dl-pred_line))
        max_trafo_err=np.max(np.abs(dt-pred_trafo))
        print(f'P={P:.3f} h={ht}: max line err={max_line_err:.2e}, max trafo err={max_trafo_err:.2e}, ext={de}')
        if P==232.4398792270531 and ht==0.48:
            print('direct line9', dl[9], 'pred', pred_line[9], 'limit', 152.467)
            print('direct abs max violations?')
            lims=pd.read_csv('limits.csv')['normal_mw'].to_numpy()
            d=np.concatenate([dl,dt]); pred=np.concatenate([pred_line,pred_trafo])
            print('max direct abs - limit', np.max(np.abs(d)-lims))
            print('arg', np.argmax(np.abs(d)-lims))
