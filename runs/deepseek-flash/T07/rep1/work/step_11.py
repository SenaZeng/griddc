import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
base_load=net0.load.p_mw.values.copy()
L0=base_load.sum(); Pm=gens.p_max_mw.sum()
limits=pd.read_csv('limits.csv'); lim=limits.normal_mw.values
br_order=[f'line_{i}' for i in range(len(net0.line))]+[f'trafo_{i}' for i in range(len(net0.trafo))]
assert list(limits.branch_id)==br_order

def flows(h,D):
    net=pp.from_json('network.json')
    net.load['p_mw']=h*base_load
    idx=net.load.index.max()+1
    net.load.loc[idx]={'name':None,'bus':6,'p_mw':D,'q_mvar':0.0,'const_z_p_percent':0.0,
        'const_z_q_percent':0.0,'const_i_p_percent':0.0,'const_i_q_percent':0.0,
        'sn_mva':np.nan,'scaling':1.0,'in_service':True,'type':None,'controllable':False}
    G=h*L0+D
    for _,r in gens.iterrows():
        n,i=r.gen_id.rsplit('_',1); i=int(i)
        net[n].at[i,'p_mw']=r.p_max_mw*G/Pm
    net.sn_mva=100.0
    pp.rundcpp(net,trafo_model='t', check_connectivity=True)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    return f, net

f_a,netA=flows(1.0,0.0)
f_b,_=flows(0.0,1.0)
f_c,netC=flows(0.5,50.0)
print('dev',np.abs(f_c-(0.5*f_a+50*f_b)).max())
print('ext grid',netC.res_ext_grid.p_mw.values, 'rule',197*(0.5*L0+50)/Pm)
print('sum gen check', netC.res_gen.p_mw.sum(), netC.res_sgen.p_mw.sum(), netC.res_load.p_mw.sum())
np.save('fa.npy',f_a); np.save('fb.npy',f_b)
h=pd.read_csv('load_profile.csv').h.values
upper=[];lower=[]
for j in range(len(f_a)):
    a,b,L=f_a[j],f_b[j],lim[j]
    for t,hh in enumerate(h):
        v=a*hh
        if abs(b)<1e-12: continue
        d1=(L-v)/b; d2=(-L-v)/b
        lower.append((min(d1,d2),j,t)); upper.append((max(d1,d2),j,t))
u=min(upper); l=max(lower)
print('Dmax',u,'lower',l)
print(limits.iloc[u[1]].to_dict(), 'h=',h[u[2]], 'hour',u[2]+1)
