import pandapower as pp, pandas as pd, numpy as np, json
pd.set_option('display.width',250)
net0=pp.from_json('network.json')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
h=lp['h'].values
print('n hours',len(h),'hmin',h.min())
Dload=net0.load.groupby('bus').p_mw.sum()
print('total load h=1',net0.load.p_mw.sum())
print('total cap',gens.p_max_mw.sum())
print('load buses',Dload.to_dict())
print(gens.groupby('bus').p_max_mw.sum().to_dict())

def run(hval, Pd):
    net=net0.deepcopy()
    net.load['p_mw']=net0.load.p_mw*hval
    # data center at bus 6
    idx=net.load.index[net.load.bus==6]
    net.load.loc[idx,'p_mw']+=Pd
    tot=net.load.p_mw.sum()
    C=gens.p_max_mw.sum()
    f=tot/C
    for gid,pmax,bus in zip(gens.gen_id,gens.p_max_mw,gens.bus):
        kind,i=gid.rsplit('_',1); i=int(i)
        p=pmax*f
        if kind=='gen': net.gen.loc[i,'p_mw']=p
        elif kind=='sgen': net.sgen.loc[i,'p_mw']=p
        elif kind=='ext_grid': net.ext_grid.loc[i,'p_mw']=p
    pp.rundcpp(net)
    res={}
    for i in net.line.index: res[f'line_{i}']=net.res_line.loc[i,'p_mw']
    for i in net.trafo.index: res[f'trafo_{i}']=net.res_trafo.loc[i,'p_mw']
    return res, f
rA,fA=run(0.0,0.0)
rB,fB=run(0.0,1.0)
rC,fC=run(1.0,0.0)
print('dispatch ratio A',fA,'B',fB)
for k in rA:
    print(k, round(rA[k],4), round(rB[k],4), round(rC[k],4), round(rC[k]-1.0*rB[k],4))
