import numpy as np, pandas as pd, pandapower as pp, copy, json
net=pp.from_json('network.json'); g=pd.read_csv('generators.csv'); A=np.load('A.npy');B=np.load('B.npy')
ub=np.load('ub.npy');T=len(ub);x=np.load('lpsol3.npy')
P=x[0];D=x[1:1+T];r=x[1+T:1+2*T];X=P-D+r
h=pd.read_csv('load_profile.csv').h.values; lim=pd.read_csv('limits.csv')
Gt=g.p_max_mw.sum()
def sim(t, xv):
    n=copy.deepcopy(net)
    # dispatch per rule A
    tot=net.load.p_mw.sum()*h[t]+xv
    n.gen['p_mw']=[tot*g[(g.bus==b)&(g.gen_id.str.startswith('gen'))].p_max_mw.sum()/Gt for b in n.gen.bus]
    n.sgen['p_mw']=[tot*g[(g.bus==b)&(g.gen_id.str.startswith('sgen'))].p_max_mw.sum()/Gt for b in n.sgen.bus]
    n.ext_grid['p_mw']=[tot*g[(g.bus==b)&(g.gen_id.str.startswith('ext_grid'))].p_max_mw.sum()/Gt for b in n.ext_grid.bus]
    n.load['p_mw']=net.load.p_mw*h[t]
    # add data center load at bus 6
    dc=pd.DataFrame({'name':None,'bus':[6],'p_mw':[xv],'q_mvar':[0.0],'in_service':[True],'type':[None],'scaling':[1.0],'controllable':[False]})
    n.load=pd.concat([n.load,dc],ignore_index=True)
    pp.rundcpp(n)
    fl=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
    return fl
worst=[628, 6366, 1495, 1500, 8442, 100]
mx=0
for t in worst:
    fl=sim(t,X[t]); lin=A*h[t]+B*X[t]
    print(t,"diff",np.abs(fl-lin).max(), "max ratio", np.abs(fl).max()/1, "viol",(np.abs(fl)-lim.normal_mw.values).max())
    mx=max(mx,(np.abs(fl)-lim.normal_mw.values).max())
print("max viol over sample",mx)
print("line_9 flow at 628:", sim(628,X[628])[9], "limit", lim.normal_mw[9])
