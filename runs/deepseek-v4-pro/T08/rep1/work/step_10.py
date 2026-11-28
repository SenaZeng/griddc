import pandapower as pp, pandas as pd, numpy as np, copy, json
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')
opt=json.load(open('opt_flex.json'))
P=opt['P']; q=opt['q']
total_cap=gens.p_max_mw.sum()
B=net.load.p_mw.sum()
# Run full DC for each hour with q, generation shares, extract line/trafo flows
max_viol=0
for t in range(24):
    nt=copy.deepcopy(net)
    h=lp.h.iloc[t]
    nt.load['p_mw']=net.load['p_mw']*h
    nt.load['q_mvar']=net.load['q_mvar']*h
    pp.create_load(nt, 22, p_mw=q[t], q_mvar=0.0, name='dc')
    total_load=B*h + q[t]
    nt.gen['p_mw']=(gens.iloc[:10]['p_max_mw'].values/total_cap)*total_load
    nt.sgen['p_mw']=(gens.iloc[10:32]['p_max_mw'].values/total_cap)*total_load
    pp.rundcpp(nt, trafo_model='pi', check_connectivity=False, init='flat')
    flows=np.concatenate([nt.res_line.p_from_mw.values, nt.res_trafo.p_hv_mw.values])
    viol=np.max(np.abs(flows)-limits.normal_mw.values)
    if viol>max_viol: max_viol=viol
    if t in [0,15,16,17,18,19,20,23]:
        bind=np.where(np.abs(np.abs(flows)-limits.normal_mw.values)<1e-5)[0]
        print('hour',t+1,'q',q[t],'max abs flow',np.max(np.abs(flows)),'binding idx',bind, 'viol',viol)
print('max_viol', max_viol)
# also check ext_grid output = rule A share for ext_grid
nt=copy.deepcopy(net); h=lp.h.iloc[0]; total_load=B*h+q[0]
nt.load['p_mw']=net.load['p_mw']*h; nt.load['q_mvar']=net.load['q_mvar']*h
pp.create_load(nt,22,p_mw=q[0],q_mvar=0)
nt.gen['p_mw']=(gens.iloc[:10]['p_max_mw'].values/total_cap)*total_load
nt.sgen['p_mw']=(gens.iloc[10:32]['p_max_mw'].values/total_cap)*total_load
pp.rundcpp(nt, trafo_model='pi', check_connectivity=False, init='flat')
print('ext p', nt.res_ext_grid.p_mw.values, 'expected share', 197/total_cap*total_load)
