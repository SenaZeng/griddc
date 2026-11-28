import pandapower as pp, pandas as pd, numpy as np, copy
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
lp=pd.read_csv('load_profile.csv')
load_bus=net.load.groupby('bus')['p_mw'].sum()
total_cap=gens.p_max_mw.sum(); B=load_bus.sum()
cap_bus=gens.groupby('bus')['p_max_mw'].sum()
buses=net.bus.index.tolist(); n=len(buses)
L0=np.zeros(n)
for b,v in load_bus.items(): L0[b]=v
cap=np.zeros(n)
for b,v in cap_bus.items(): cap[b]=v
e22=np.zeros(n); e22[22]=1
PTDF_l=np.load('PTDF_l.npy'); PTDF_t=np.load('PTDF_t.npy')
t=0; q=0; h=lp.h.iloc[t]
inj=cap/total_cap*(B*h+q)-L0*h-q*e22
print('inj sum',inj.sum(),'inj nonzeros')
for i in range(n):
    if inj[i]!=0: print(i, inj[i])
fl=PTDF_l@inj; ft=PTDF_t@inj
print('pred line')
print(fl)
print('pred trafo')
print(ft)

# Now full run but with direct loads only (no gens? gen shares)
nt=copy.deepcopy(net)
nt.load['p_mw']=net.load['p_mw']*h
nt.load['q_mvar']=net.load['q_mvar']*h
pp.create_load(nt, 22, p_mw=q, q_mvar=0.0, name='dc')
total_load=B*h+q
nt.gen['p_mw']=(gens.iloc[:10]['p_max_mw'].values/total_cap)*total_load
nt.sgen['p_mw']=(gens.iloc[10:32]['p_max_mw'].values/total_cap)*total_load
pp.rundcpp(nt, trafo_model='pi', check_connectivity=False, init='flat')
rl=nt.res_line.p_from_mw.values.copy(); rt=nt.res_trafo.p_hv_mw.values.copy()
print('full line')
print(rl)
print('full trafo')
print(rt)
print('diff line', rl-fl)
print('diff trafo', rt-ft)
print('ext_grid p', nt.res_ext_grid.p_mw.values, 'total gen non slack', nt.gen.p_mw.sum()+nt.sgen.p_mw.sum(), 'load', nt.load.p_mw.sum())
# Maybe net.gen p_mw changed due to gen max? no
print('gen p sum', nt.gen.p_mw.sum(), 'sgen p sum', nt.sgen.p_mw.sum())
print('bus injection full: compute by bus from res?')
# pandapower res_bus has p_mw? For dc, res_bus.p_mw = bus net injection? print
print(nt.res_bus[['p_mw']].head(10))
print('res_bus sum', nt.res_bus.p_mw.sum())
# Compare res_bus p with inj
print('res_bus inject maybe')
print(nt.res_bus.p_mw.values)
