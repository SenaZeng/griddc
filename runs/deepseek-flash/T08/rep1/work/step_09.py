import pandapower as pp, numpy as np, pandas as pd, json, copy
net0 = pp.from_json('network.json')
PTDF=np.load('ptdf.npy')
gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=24
pmax=gens.groupby('bus').p_max_mw.sum().reindex(range(nb), fill_value=0.0).values
Ptot=gens.p_max_mw.sum()
L0=net0.load.groupby('bus').p_mw.sum().reindex(range(nb),fill_value=0.0).values
print('Ptot',Ptot,'L0tot',L0.sum())
bus22=22
def flows(h,D):
    S=h*L0.sum()+D
    inj=-L0*h + pmax*S/Ptot
    inj[bus22]-=D
    assert abs(inj.sum())<1e-9, inj.sum()
    return PTDF@inj, inj
# verify with pandapower for a case
def pp_flows(h,D):
    n=copy.deepcopy(net0)
    n.load['p_mw']=n.load['p_mw']*h
    n.gen.drop(n.gen.index,inplace=True)
    n.sgen.drop(n.sgen.index,inplace=True)
    S=h*L0.sum()+D
    for b,p in enumerate(pmax):
        if p>0: pp.create_sgen(n,bus=b,p_mw=p*S/Ptot,q_mvar=0)
    pp.create_load(n,bus=bus22,p_mw=D,q_mvar=0)
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
for (h,D) in [(1.0,0.0),(1.0,500.0),(0.6,200.0)]:
    f1,inj=flows(h,D); f2=pp_flows(h,D)
    print(h,D, np.abs(f1-f2).max())
