import pandapower as pp, pandas as pd, numpy as np, copy
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
lp=pd.read_csv('load_profile.csv')
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum(); B=load_bus.sum()
cap_bus=gens.groupby('bus')['p_max_mw'].sum()
n=len(net.bus)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
PTDF_l=np.load('PTDF_l.npy'); PTDF_t=np.load('PTDF_t.npy')
PTDF=np.vstack([PTDF_l, PTDF_t])

def pred_flow(t, q):
    h=lp.h.iloc[t]
    inj=cap/total_cap*(B*h+q)-L0*h-q*e22
    return -PTDF@inj

def run_full(t,q):
    nt=copy.deepcopy(net)
    h=lp.h.iloc[t]
    nt.load['p_mw']=net.load['p_mw']*h
    nt.load['q_mvar']=net.load['q_mvar']*h
    pp.create_load(nt, 22, p_mw=q, q_mvar=0.0, name='dc')
    total_load=B*h+q
    nt.gen['p_mw']=(gens.iloc[:10]['p_max_mw'].values/total_cap)*total_load
    nt.sgen['p_mw']=(gens.iloc[10:32]['p_max_mw'].values/total_cap)*total_load
    pp.rundcpp(nt, trafo_model='pi', check_connectivity=False, init='flat')
    return np.concatenate([nt.res_line.p_from_mw.values, nt.res_trafo.p_hv_mw.values])

for t in [0,5,11,23]:
    for q in [0, 50, 200, 400]:
        f=pred_flow(t,q); g=run_full(t,q)
        print('t',t,'q',q,'max diff',np.max(np.abs(f-g)), 'sumdiff', np.sum(np.abs(f-g)))
