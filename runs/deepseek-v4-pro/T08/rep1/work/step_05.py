import pandapower as pp, pandas as pd, numpy as np, copy
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
lp=pd.read_csv('load_profile.csv')
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum()
B=load_bus.sum()
# capacity by bus (all units)
cap_bus=gens.groupby('bus')['p_max_mw'].sum()
# load profile vector by bus for a given hour: h*load_bus, aligned all buses
buses=net.bus.index.tolist()
n=len(buses)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
# PTDF loaded
PTDF_l=np.load('PTDF_l.npy'); PTDF_t=np.load('PTDF_t.npy')

def pred_flow(t, q):
    h=lp.h.iloc[t]
    inj=cap/total_cap*(B*h+q) - L0*h - q*e22
    fl=PTDF_l@inj
    ft=PTDF_t@inj
    return fl,ft

def run_full(t,q):
    nt=copy.deepcopy(net)
    h=lp.h.iloc[t]
    # set loads: existing loads scaled h
    nt.load['p_mw'] = net.load['p_mw']*h
    nt.load['q_mvar'] = net.load['q_mvar']*h
    # add datacenter load at bus22
    pp.create_load(nt, 22, p_mw=q, q_mvar=0.0, name='dc')
    # set gen/sgen p_mw according to gens.csv shares
    total_load=B*h+q
    nt.gen['p_mw'] = (gens.iloc[:10]['p_max_mw'].values/total_cap)*total_load
    nt.sgen['p_mw'] = (gens.iloc[10:32]['p_max_mw'].values/total_cap)*total_load
    # ext_grid remains slack
    try:
        pp.rundcpp(nt, trafo_model='pi', check_connectivity=False, init='flat')
    except Exception as ex:
        print('run failed', ex)
        return None,None
    return nt.res_line.p_from_mw.values.copy(), nt.res_trafo.p_hv_mw.values.copy()

# test random scenarios
for t in [0,5,11,23]:
    for q in [0, 100, 300, 500]:
        fl,ft=pred_flow(t,q)
        rl,rt=run_full(t,q)
        if rl is None:
            print('fail')
            continue
        print('t',t,'q',q,'line max diff',np.max(np.abs(fl-rl)),'trafo max diff',np.max(np.abs(ft-rt)))
        # print ext_grid res
        # need not
