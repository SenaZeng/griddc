import numpy as np, pandas as pd, pandapower as pp, json
a=np.load('a.npy'); b=np.load('b.npy'); F=np.load('F.npy'); h=np.load('h.npy')
sol=np.load('sol.npz'); P=float(sol['P']); d=sol['d']; r=sol['r']; P_rigid=float(sol['P_rigid'])
T=len(h); x=P-d+r
gens=pd.read_csv('generators.csv'); S=gens.p_max_mw.sum()
net=pp.from_json('network.json'); net.load['scaling']=1.0
base=net.load.p_mw.copy(); L0=base.sum()
dc=pp.create_load(net,bus=6,p_mw=0.0,q_mvar=0.0)
def check(t, xt):
    net.load['p_mw']=base*h[t]; net.load.at[dc,'p_mw']=xt
    tot=L0*h[t]+xt
    for _,row in gens.iterrows():
        tbl,idx=row['gen_id'].rsplit('_',1); idx=int(idx)
        if tbl=='ext_grid': continue
        net[tbl].at[idx,'p_mw']=row['p_max_mw']*tot/S
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    return np.max(np.abs(f)-F), f
# check worst hours for flexible solution
flows=np.outer(h,a)+np.outer(x,b)
margin=(np.abs(flows)-F)
idx=np.unravel_index(np.argmax(margin),margin.shape)
print('worst (t,line):',idx,'margin',margin[idx])
for t in [int(idx[0]), int(np.argmin(h)), int(np.argmax(h)), 0, T-1]:
    v,_=check(t,x[t]); print('hour',t+1,'h=',h[t],'x=',x[t],'max viol direct rundcpp:',v)
# rigid binding check
fr=np.outer(h,a)+P_rigid*b
mr=np.abs(fr)-F
i2=np.unravel_index(np.argmax(mr),mr.shape)
print('rigid worst:',i2, mr[i2], 'h=',h[i2[0]])
v,_=check(int(i2[0]),P_rigid); print('rigid direct viol:',v)
v,_=check(int(np.argmin(h)),P_rigid+1e-3); print('rigid+0.001 at min-h hour viol:',v)
# final feasibility summary of flex solution
C=np.cumsum(d);R=np.cumsum(r)
assert d.min()>=-1e-9 and r.min()>=-1e-9
assert d.max()<=0.3*P+1e-9 and r.max()<=0.15*P+1e-9
assert d.sum()<=0.001*P*T+1e-6
assert abs(C[-1]-R[-1])<1e-8
assert np.all(R<=C+1e-8)
C6=np.concatenate([np.zeros(6),C[:-6]])
assert np.all(R>=C6-1e-8)
assert np.max(np.abs(flows)-F)<1e-8
print('all checks passed')
ans={"value": round(P,6), "rigid_value": round(P_rigid,6)}
json.dump(ans,open('answer.json','w'))
print(ans)