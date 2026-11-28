import pandapower as pp, pandas as pd, numpy as np, copy, json
H=np.load('H.npy')
net=pp.from_json('network.json')
g=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(net.bus)
load_b=np.zeros(nb)
for _,r in net.load.iterrows(): load_b[int(r.bus)]+=r.p_mw
L=load_b.sum()
G=np.zeros(nb)
for _,r in g.iterrows(): G[int(r.bus)]+=r.p_max_mw
Ptot=G.sum(); G=G/Ptot
u=G.copy(); u[0]-=1.0
A=H@(G*L-load_b)
ul=H@u
# limits
print(lim.branch_id.tolist()==["line_%d"%i for i in range(33)]+["trafo_%d"%i for i in range(5)])
F=lim.normal_mw.values
print("L",L,"Ptot",Ptot)
print("h range",lp.h.min(),lp.h.max())
# verify H vs rundcpp random
n=copy.deepcopy(net)
n.load['p_mw']*=0.7
for s in n.sgen.index: n.sgen.at[s,'p_mw']=0.0
for s in n.gen.index: n.gen.at[s,'p_mw']=0.0
inj=G*L*0.7
# set as sgen injections
for b in range(nb):
    pp.create_sgen(n,bus=b,p_mw=inj[b],q_mvar=0)
pp.rundcpp(n)
fl=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
pred=H@(inj-n.load.p_mw.groupby(n.load.bus).sum().reindex(range(nb),fill_value=0).values)
print("maxdiff",np.abs(fl-pred).max())
np.save('A.npy',A); np.save('ul.npy',ul)
print("A",A[:6]); print("ul",ul[:6]); print("F top",F[:6])