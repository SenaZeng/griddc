import json, numpy as np, pandas as pd
a=np.load('a.npy'); b=np.load('b.npy')
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv'); gen=pd.read_csv('generators.csv')
L=lim.normal_mw.values; hs=lp.h.values; Psum=gen.p_max_mw.sum(); Lt=2801.265
ub=[]
for j in range(len(L)):
    for h in hs:
        if abs(b[j])>1e-12:
            ub.append(((-L[j]-h*a[j])/b[j] if b[j]<0 else (L[j]-h*a[j])/b[j], lim.branch_id[j], h))
P=min(min(ub)[0], Psum-Lt*hs.max())
P=max(P,0.0)
json.dump({"value": round(float(P),6)}, open('answer.json','w'))
print(open('answer.json').read())

src = '''"""T07: max constant datacenter load (bus 6) with rule-A proportional dispatch, DC power flow.
Flows are affine in h and P_dc:  f_j(t) = h(t)*a_j + P_dc*b_j
(a = flows at h=1,P_dc=0 ; b = flows at h=0,P_dc=1).  Max P_dc from |f|<=limit and D_total<=sum(Pmax).
"""
import pandapower as pp, pandas as pd, numpy as np, json
gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Psum=gen.p_max_mw.sum(); DC_BUS=6; Lt=None
def flows(h,pdc):
    global Lt
    n=pp.from_json('network.json'); Lt=n.load.p_mw.sum()
    D=h*Lt+pdc
    n.load['p_mw']=n.load.p_mw*h
    n.load.loc[len(n.load)]={'name':'dc','bus':DC_BUS,'p_mw':pdc,'q_mvar':0.0,'scaling':1.0,'in_service':True,
        'type':None,'controllable':False,'sn_mva':np.nan,'const_z_p_percent':0.0,'const_z_q_percent':0.0,
        'const_i_p_percent':0.0,'const_i_q_percent':0.0}
    for _,r in gen.iterrows():
        p=r.p_max_mw*D/Psum; gid=r.gen_id
        if gid.startswith('gen_'): n.gen.loc[int(gid.split('_')[-1]),'p_mw']=p
        elif gid.startswith('sgen_'): n.sgen.loc[int(gid.split('_')[-1]),'p_mw']=p
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
a=flows(1.0,0.0); b=flows(0.0,1.0)
L=lim.normal_mw.values; hs=lp.h.values
ub=[((-L[j]-h*a[j])/b[j] if b[j]<0 else (L[j]-h*a[j])/b[j], lim.branch_id[j], h)
    for j in range(len(L)) for h in hs if abs(b[j])>1e-12]
best=min(ub); cap=Psum-Lt*hs.max()
P=max(0.0, min(best[0], cap))
print('binding', best, 'capacity bound', cap, 'P_max =', P)
json.dump({"value": round(float(P),6)}, open('answer.json','w'))
'''
open('solver.py','w').write(src)
print('saved solver.py')
