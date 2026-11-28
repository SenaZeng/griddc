import pandapower as pp, pandas as pd, numpy as np
net0 = pp.from_json('network.json'); nb=len(net0.bus)
Hs=dict(np.load('Hs.npz')); m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
def model_flows(H, h, Pc, cont=None):
    L=h*load.sum(); p=gfrac*(L+Pc)-load*h; p[7]-=Pc
    return H@p
h=0.9; Pc=157.3
H=Hs['none']; f=model_flows(H,h,Pc)
n=net0.deepcopy()
n.load['p_mw']=n.load.p_mw*h; n.sgen['p_mw']=0.0; n.gen['p_mw']=0.0
L=h*load.sum()
for b in range(nb): pp.create_sgen(n,b,p_mw=gfrac[b]*(L+Pc))
pp.create_load(n,7,p_mw=Pc)
pp.rundcpp(n)
fa=np.concatenate([n.res_line.sort_index().p_from_mw.values, n.res_trafo.sort_index().p_hv_mw.values])
print("slack:", n.res_ext_grid.p_mw.values, "maxdiff", np.abs(fa-f).max())
# contingency test: line_0 out
Hc=Hs['line_0']
n2=net0.deepcopy(); n2.line.at[0,'in_service']=False
n2.load['p_mw']=n2.load.p_mw*h; n2.sgen['p_mw']=0.0; n2.gen['p_mw']=0.0
for b in range(nb): pp.create_sgen(n2,b,p_mw=gfrac[b]*(L+Pc))
pp.create_load(n2,7,p_mw=Pc)
pp.rundcpp(n2)
print("still in service rows:", n2.line.in_service.values)
f2=np.concatenate([n2.res_line.p_from_mw.values, n2.res_trafo.sort_index().p_hv_mw.values])
print("maxdiff cont:", np.abs(f2-Hc@p).max() if False else np.abs(f2-model_flows(Hc,h,Pc)).max())
