import pandapower as pp, pandas as pd, numpy as np, json
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')

def run(hval, Pd):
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
    return res, f, net
rA,_,_=run(0.0,0.0)
rB,_,_=run(0.0,1.0)
rC,_,_=run(1.0,0.0)
rD,_,nD=run(1.0,50.0)
diff=[]
for k in rA:
    diff.append((k, rC[k], rB[k], rD[k], rD[k]-(rC[k]+50*rB[k])))
for d in diff: print(d[0], *[round(x,5) for x in d[1:]])
