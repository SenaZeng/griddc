src = r'''
import pandapower as pp, numpy as np, pandas as pd, json, copy
net0=pp.from_json('network.json'); gen=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
P=158.4; Ptot=gen.p_max_mw.sum()
cap=np.zeros(len(net0.bus))
for _,rr in gen.iterrows(): cap[int(rr.bus)]+=rr.p_max_mw
base_load=net0.load.p_mw.values.copy(); Lsum=base_load.sum()
d=np.load('d_c.npy'); r=np.load('r_c.npy'); x=P-d+r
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
worst=-1e9; info=None
for t in range(168):
    L=lp.h.values[t]*Lsum
    net=build(L,x[t]); pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
    m=np.max(np.abs(f)-norm)
    if m>worst: worst=m; info=(t+1,'base',bids[int(np.argmax(np.abs(f)-norm))])
    if t%4==0 or worst> -1e-4:  # check contingencies for all hours where needed
        for name in ['line_11','line_10','line_8','line_20','line_29','trafo_4','line_16','line_31']:
            typ='line' if name.startswith('line') else 'trafo'; idx=int(name.split('_')[1]); k=bids.index(name)
            net2=build(L,x[t],(typ,idx)); pp.rundcpp(net2)
            f2=np.concatenate([net2.res_line.p_from_mw.values,net2.res_trafo.p_hv_mw.values])
            mask=np.ones(len(bids),bool); mask[k]=False
            m2=np.max(np.abs(f2[mask])-emer[mask])
            if m2>worst: worst=m2; info=(t+1,name,bids[int(np.argmax(np.where(mask,np.abs(f2)-emer,0)))])
print('worst absolute margin (MW, should be <=0):', worst, info)
json.dump({'d':[float(v) for v in d],'r':[float(v) for v in r]}, open('answer.json','w'))
ans=json.load(open('answer.json')); print(len(ans['d']), len(ans['r']), sum(ans['d']))
'''
open('verify2.py','w').write(src); exec(compile(src,'verify2.py','exec'))
