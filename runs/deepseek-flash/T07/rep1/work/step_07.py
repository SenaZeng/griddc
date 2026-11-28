import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
base_load=net0.load.p_mw.values.copy()
L0=base_load.sum(); Pm=gens.p_max_mw.sum()
limits=pd.read_csv('limits.csv')
br_order=[f'line_{i}' for i in range(len(net0.line))]+[f'trafo_{i}' for i in range(len(net0.trafo))]
assert list(limits.branch_id)==br_order, (list(limits.branch_id),br_order)
lim=limits.normal_mw.values

def flows(h,D):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*base_load
    G=h*L0+D
    for _,r in gens.iterrows():
        n,i=r.gen_id.rsplit('_',1); i=int(i)
        val=r.p_max_mw*G/Pm
        net[n].at[i,'p_mw']=val
        if n=='gen': net[n].at[i,'slack']=False
    net.sn_mva=100.0
    pp.rundcpp(net,trafo_model='t', check_connectivity=True)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return f, net

f_a,_=flows(1.0,0.0)
f_b,_=flows(0.0,1.0)
f_c,net=flows(0.5,50.0)
pred=0.5*f_a+50*f_b
print('max dev', np.abs(f_c-pred).max())
print('slack usage check: ext grid p', net.res_ext_grid.p_mw.values)
np.save('fa.npy',f_a); np.save('fb.npy',f_b)
print(pd.DataFrame({'br':br_order,'alpha':f_a,'beta':f_b,'lim':lim}).to_string())
