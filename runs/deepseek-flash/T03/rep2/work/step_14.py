import pandapower as pp, numpy as np, pandas as pd, copy
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
bids=['line_%d'%i for i in range(len(net.line))]+['trafo_%d'%i for i in range(len(net.trafo))]
def set_dispatch(n,S):
    for e in ['gen','sgen','ext_grid']: n[e].p_mw=0.0
    for _,r in gens.iterrows():
        p=r.gen_id.split('_'); i=int(p[-1]); n['_'.join(p[:-1])].at[i,'p_mw']=r.p_max_mw/P*S
def fl(n): pp.rundcpp(n); return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
n1=copy.deepcopy(net); set_dispatch(n1,L); a=fl(n1)
n2=copy.deepcopy(net); n2.trafo.tap_pos=0.0; set_dispatch(n2,L); b=fl(n2)
print('tap diff max', np.abs(a-b).max())
n3=copy.deepcopy(net); n3.trafo.tap_pos=3.0; set_dispatch(n3,L); c=fl(n3)
print('tap=3 diff max', np.abs(a-c).max())
print(np.round(a,3)); print(np.round(c,3))
