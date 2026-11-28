import pandapower as pp, numpy as np, pandas as pd
from pandapower.pypower.idx_brch import F_BUS,T_BUS,BR_X,TAP
net=pp.from_json('network.json')
ppc0net=net
gens=pd.read_csv('generators.csv')
rng=np.random.default_rng(1)
g=rng.uniform(0.2,1,len(gens))*gens.p_max_mw.values
g[len(net.gen):len(net.gen)+len(net.sgen)] # order
ng=len(net.gen); nse=len(net.sgen)
net.gen.p_mw=g[:ng]
net.sgen.p_mw=g[ng:ng+nse]
d=50.0
# add data center as extra sgen at bus 1
net.load.loc[len(net.load)] = [None,1,d,0,None,None,None,None,True,None]
net.sgen.p_mw = g[ng:ng+nse]
pp.rundcpp(net)
res_pp = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

# my model
ppc=ppc0net._ppc
br=ppc['branch']; bus=ppc['bus']; nb=bus.shape[0]; nl=br.shape[0]
f=br[:,F_BUS].astype(int); t=br[:,T_BUS].astype(int)
x=br[:,BR_X]; tap=np.where(br[:,TAP]==0,1.0,br[:,TAP]); b=1.0/(x*tap)
C=np.zeros((nl,nb))
C[np.arange(nl),f]=1.0; C[np.arange(nl),t]=-1.0
Bf=b[:,None]*C; Bbus=C.T@Bf
ns=list(range(1,nb)); inv=np.linalg.inv(Bbus[np.ix_(ns,ns)])
M=np.zeros((nl,nb)); M[:,ns]=Bf[:,ns]@inv
load_bus=np.zeros(nb)
for _,r in ppc0net.load.iterrows():
    load_bus[int(r.bus)]+=r.p_mw
p_inj=-load_bus.copy()
for i,r in gens.iterrows(): p_inj[int(r.bus)]+=g[i]
p_inj[1]-=d
flows=M@p_inj
print('max diff', np.abs(flows-res_pp).max())
print(np.round(flows[:5],3), np.round(res_pp[:5],3))
