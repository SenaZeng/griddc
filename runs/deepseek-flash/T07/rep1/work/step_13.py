import pandapower as pp, pandas as pd, numpy as np
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
base_load=net0.load.p_mw.values.copy()
L0=base_load.sum(); Pm=gens.p_max_mw.sum()
limits=pd.read_csv('limits.csv'); lim=limits.normal_mw.values
h=pd.read_csv('load_profile.csv').h.values
Dmax=232.4398792270531

def flows(h,D,trafo_model='t'):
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
    pp.rundcpp(net,trafo_model=trafo_model, check_connectivity=True)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values]), net

def worst(D):
    m=-1e9; arg=None
    for t in range(len(h)):
        f,_=flows(h[t],D)
        r=np.abs(f)/lim
        k=np.argmax(r)
        if r[k]>m: m=r[k]; arg=(t,k,f[k])
    return m,arg
for D in [Dmax, Dmax+0.01, 200.0]:
    print(D, worst(D))
f,net=flows(0.48,Dmax)
print('line_9',net.res_line.p_from_mw[9], 'tafo pi check', flows(0.48,Dmax,'pi')[0][9])
