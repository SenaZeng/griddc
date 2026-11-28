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
L=dict(zip(lim.branch_id,lim.normal_mw))
Pd=232.4398792270531
# direct verification at binding hour
r=run(0.48,Pd)
print('line_9',r['line_9'],L['line_9'])
worst=[]
for ht in lp['h'].values:
    rr=run(ht,Pd)
    for k in rr:
        worst.append((abs(rr[k])-L[k],k,ht,rr[k],L[k]))
worst.sort(reverse=True)
print(worst[:5])
rr=run(lp['h'].values[0],Pd+1)
print('at Pd+1, line_9', rr['line_9'])
