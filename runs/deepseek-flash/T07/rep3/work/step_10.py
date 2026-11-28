import pandapower as pp, pandas as pd, numpy as np, json
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
def run(hval,Pd):
    net=net0.deepcopy()
    net.load['p_mw']=net0.load.p_mw*hval
    idx=net.load.index[net.load.bus==6]
    net.load.loc[idx,'p_mw']=net.load.loc[idx,'p_mw']+Pd
    tot=net.load.p_mw.sum(); C=gens.p_max_mw.sum(); f=tot/C
    for gid,pmax in zip(gens.gen_id,gens.p_max_mw):
        kind,i=gid.rsplit('_',1); i=int(i); p=pmax*f
        if kind=='gen': net.gen.loc[i,'p_mw']=p
        elif kind=='sgen': net.sgen.loc[i,'p_mw']=p
        else: net.ext_grid.loc[i,'p_mw']=p
    pp.rundcpp(net)
    res={}
    for i in net.line.index: res[f'line_{i}']=net.res_line.loc[i,'p_from_mw']
    for i in net.trafo.index: res[f'trafo_{i}']=net.res_trafo.loc[i,'p_hv_mw']
    return res
a=run(1.0,0.0); b=run(1.0,1.0)
b={k:b[k]-a[k] for k in a}   # sensitivity per 1 MW
L=dict(zip(lim.branch_id,lim.normal_mw))
best=None
for bid in lim.branch_id:
    al=a[bid]; bl=b[bid]; Lm=L[bid]
    for ht in lp['h'].values:
        base=ht*al
        for sgn in (1,-1):
            # sgn*(base + bl*Pd) <= Lm
            if sgn*bl>1e-12: cand=(Lm-sgn*base)/(sgn*bl)
            else: continue
            if best is None or cand<best[0]: best=(cand,bid,ht,sgn)
print(best)
Pd=best[0]
print('Pd=',repr(Pd))
# verify all constraints at that Pd at 3 decimals
worst=[]
h=lp['h'].values
for ht in list(h):
    for bid in lim.branch_id:
        fl=ht*a[bid]+Pd*b[bid]
        worst.append((abs(fl)-L[bid],bid,ht,fl))
worst.sort(reverse=True)
print(worst[:4])
# check feasibility at Pd just above
print('viol at Pd+0.01:', worst[0][0]+0.01*(abs(b[worst[0][1]])))
json.dump({"value":round(float(Pd),2)}, open('answer.json','w'))
print(open('answer.json').read())
