import pandapower as pp, pandas as pd, numpy as np, json
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Psum=gen.p_max_mw.sum(); DC_BUS=6

def flows(h,pdc):
    n=pp.from_json('network.json')
    D=h*n.load.p_mw.sum()+pdc
    n.load['p_mw']=n.load.p_mw*h
    n.load.loc[len(n.load)]={'name':'dc','bus':DC_BUS,'p_mw':pdc,'q_mvar':0.0,'scaling':1.0,'in_service':True,'type':None,'controllable':False,'sn_mva':np.nan,
        'const_z_p_percent':0.0,'const_z_q_percent':0.0,'const_i_p_percent':0.0,'const_i_q_percent':0.0}
    for _,r in gen.iterrows():
        gid=r.gen_id; p=r.p_max_mw*D/Psum
        if gid.startswith('gen_'): n.gen.loc[int(gid.split('_')[-1]),'p_mw']=p
        elif gid.startswith('sgen_'): n.sgen.loc[int(gid.split('_')[-1]),'p_mw']=p
    pp.rundcpp(n)
    f=np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return f, n

a,_=flows(1.0,0.0)
b,_=flows(0.0,1.0)
# verify linearity at random point
h0=0.77; p0=250.0
f,net=flows(h0,p0)
pred=h0*a+p0*b
print('max linearity err', np.abs(f-pred).max())
print('ext grid', net.res_ext_grid.p_mw.values, 'expected', 197*(h0*net.load.p_mw.sum()+p0-0)/Psum if False else '')
L=lim.normal_mw.values
hs=lp.h.values
# analytic bounds
lo=-np.inf; hi=np.inf
bind=None
for j in range(len(L)):
    for h in hs:
        # |h*a_j + P*b_j| <= L_j
        c=h*a[j]; bb=b[j]
        if abs(bb)<1e-12:
            if abs(c)>L[j]+1e-9: print('infeasible at h',h,j)
            continue
        p1=(L[j]-c)/bb; p2=(-L[j]-c)/bb
        if bb>0:
            hh=p1
            if hh<hi: hi=hh; bind=('upper',j,h)
        else:
            ll=p1
            if ll>lo: lo=ll; bind=('lower',j,h)
print('lo',lo,'hi',hi)
print('bind',bind)
print('a,b of binding line', a[bind[1]], b[bind[1]])
np.save('a.npy',a); np.save('b.npy',b)
