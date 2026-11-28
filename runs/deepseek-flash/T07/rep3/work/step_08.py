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
a=run(1.0,0.0); b=run(0.0,1.0)
h=lp['h'].values
Dtot=net0.load.p_mw.sum(); C=gens.p_max_mw.sum()
Ldict=dict(zip(lim.branch_id, lim.normal_mw))
bounds=[]
for bid in lim.branch_id:
    L=Ldict[bid]; al=a[bid]; bl=b[bid]
    for ht in h:
        base=ht*al
        # feasibility at Pd=0
        if abs(base)>L+1e-9: print('base violation',bid,ht,base,L)
        if bl>1e-12: bounds.append(((L-base)/bl,bid,ht,'pos'))
        elif bl<-1e-12: bounds.append(((L+base)/(-bl),bid,ht,'neg'))
        else: pass
bounds.sort(key=lambda x:x[0])
print('min bound',bounds[0], 'top5',bounds[:5])
capbound=(C-max(h)*Dtot)
print('capacity bound Pd<=',capbound)
print('max h',h.max(),'min h',h.min())
print('total max load', max(h)*Dtot)
