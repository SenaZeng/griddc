import pandapower as pp, pandas as pd, numpy as np
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Psum=gen.p_max_mw.sum(); DC_BUS=6
P=232.4398792270531
def run(h,pdc):
    n=pp.from_json('network.json')
    D=h*n.load.p_mw.sum()+pdc
    n.load['p_mw']=n.load.p_mw*h
    n.load.loc[len(n.load)]={'name':'dc','bus':DC_BUS,'p_mw':pdc,'q_mvar':0.0,'scaling':1.0,'in_service':True,'type':None,'controllable':False,'sn_mva':np.nan,
        'const_z_p_percent':0.0,'const_z_q_percent':0.0,'const_i_p_percent':0.0,'const_i_q_percent':0.0}
    for _,r in gen.iterrows():
        p=r.p_max_mw*D/Psum; gid=r.gen_id
        if gid.startswith('gen_'): n.gen.loc[int(gid.split('_')[-1]),'p_mw']=p
        elif gid.startswith('sgen_'): n.sgen.loc[int(gid.split('_')[-1]),'p_mw']=p
    pp.rundcpp(n)
    f=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    gsum=n.gen.p_mw.sum()+n.sgen.p_mw.sum()+n.res_ext_grid.p_mw.values.sum()
    return f, gsum, D, n
L=lim.normal_mw.values
worst=0; worstit=None
for t,h in enumerate(lp.h.values):
    f,g,D,_=run(h,P)
    r=np.abs(f)/L
    i=r.argmax()
    if r[i]>worst: worst=r[i]; worstit=(t+1,h,lim.branch_id[i],f[i],L[i])
    assert abs(g-D)<1e-6
print('worst ratio',worst,worstit)
f,g,D,n=run(0.48,P+0.5)
print('at P+0.5: line9',f[9],'limit',L[9],'viol',abs(f[9])-L[9])
f,g,D,n=run(0.48,P*0.5)
print('at half P: max ratio', (np.abs(f)/L).max())
