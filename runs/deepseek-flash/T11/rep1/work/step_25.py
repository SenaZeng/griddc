src = r'''
import pandapower as pp, numpy as np, pandas as pd, json, copy, networkx as nx
net0=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
P=158.4; Ptot=gen.p_max_mw.sum()
cap=np.zeros(len(net0.bus))
for _,rr in gen.iterrows(): cap[int(rr.bus)]+=rr.p_max_mw
base_load=net0.load.p_mw.values.copy(); Lsum=base_load.sum()
ans=json.load(open('answer.json')); d=np.array(ans['d']); r=np.array(ans['r']); x=P-d+r
norm=lim.normal_mw.values; emer=lim.emergency_mw.values; bids=list(lim.branch_id)
def build(L,xx,out=None):
    net=copy.deepcopy(net0)
    net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    net.load['p_mw']=base_load*(L/Lsum)
    for b in range(len(net.bus)):
        if cap[b]>0: pp.create_sgen(net,b,p_mw=cap[b]/Ptot*(L+xx))
    pp.create_load(net,6,p_mw=xx)
    if out is not None:
        t,k=out
        if t=='line': net.line.at[k,'in_service']=False
        else: net.trafo.at[k,'in_service']=False
    return net
worst=0; info=None
hours=[0,20,39,45,60,100,130,160,167]
for t in hours:
    L=lp.h.values[t]*Lsum
    for k,name in enumerate(bids):
        if name=='line_9': continue
        typ='line' if name.startswith('line') else 'trafo'; idx=int(name.split('_')[1])
        net=build(L,x[t],(typ,idx)); pp.rundcpp(net)
        f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
        mask=np.ones(len(bids),bool); mask[k]=False
        ratio=np.max(np.abs(f[mask])/emer[mask])
        if ratio>worst: worst=ratio; info=(t+1,name,bids[int(np.argmax(np.where(mask,np.abs(f)/emer,0)))],np.abs(f[mask]).max())
    net=build(L,x[t]); pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    ratio=np.max(np.abs(f)/norm)
    if ratio>worst: worst=ratio; info=(t+1,'base',bids[int(np.argmax(np.abs(f)/norm))])
    print('hour',t+1,'ok, external grid p=',round(net.res_ext_grid.p_mw.values.sum(),9))
print('worst ratio',worst,info)
'''
open('verify.py','w').write(src); exec(compile(src,'verify.py','exec'))
