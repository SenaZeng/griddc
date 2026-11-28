import numpy as np, pandas as pd, pandapower as pp, copy
net=pp.from_json('network.json'); g=pd.read_csv('generators.csv'); M=np.load('M.npy')
h=pd.read_csv('load_profile.csv').h.values; Gt=g.p_max_mw.sum()
t=628; xv=216.0
n=copy.deepcopy(net)
tot=net.load.p_mw.sum()*h[t]+xv
n.gen['p_mw']=[tot*g[(g.bus==b)&(g.gen_id.str.startswith('gen'))].p_max_mw.sum()/Gt for b in n.gen.bus]
n.sgen['p_mw']=[tot*g[(g.bus==b)&(g.gen_id.str.startswith('sgen'))].p_max_mw.sum()/Gt for b in n.sgen.bus]
n.load['p_mw']=net.load.p_mw.values*h[t]
n.load=pd.concat([n.load,pd.DataFrame({'name':[None],'bus':[6],'p_mw':[xv],'q_mvar':[0.0],'in_service':[True],'type':[None],'scaling':[1.0],'controllable':[False]})],ignore_index=True)
print("sum gen",n.gen.p_mw.sum(),"sum sgen",n.sgen.p_mw.sum(),"sum load",n.load.p_mw.sum(),"tot",tot)
pp.rundcpp(n)
fl=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
Pinj=np.zeros(24)
for _,row in n.gen.iterrows(): Pinj[int(row.bus)]+=row.p_mw
for _,row in n.sgen.iterrows(): Pinj[int(row.bus)]+=row.p_mw
for _,row in n.load.iterrows(): Pinj[int(row.bus)]-=row.p_mw
print("sum Pinj",Pinj.sum())
fl2=M@Pinj
print("diff",np.abs(fl-fl2).max())
print(fl[:5],fl2[:5])
print("res_ext_grid",n.res_ext_grid)
