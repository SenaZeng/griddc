import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv'); lim = pd.read_csv('limits.csv')
L = net.load.p_mw.sum(); Ptot = gen.p_max_mw.sum()
pmax_bus = gen.groupby('bus').p_max_mw.sum()

def maxviol(D):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True); n.sgen.drop(n.sgen.index, inplace=True); n.gen.drop(n.gen.index, inplace=True)
    inj = {b:0.0 for b in n.bus.index}
    for b,p in net.load.groupby('bus').p_mw.sum().items(): inj[b]-=p
    for b,p in pmax_bus.items(): inj[b]+=p*(L+D)/Ptot
    inj[8]-=D
    for b,v in inj.items():
        if abs(v)>1e-12: pp.create_sgen(n,b,-v)
    pp.rundcpp(n)
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    labels=[f"line_{i}" for i in n.line.index]+[f"trafo_{i}" for i in n.trafo.index]
    li = lim.set_index('branch_id').normal_mw
    lims = np.array([li[x] for x in labels])
    v = np.abs(f)-lims
    return v, labels, f, lims, n

Dstar = (153.281+131.586729)/0.088106
v,labels,f,lims,n = maxviol(246.22997499993)
i=np.argmax(v); print("Dstar",Dstar,"max viol",v[i],labels[i],f[i],lims[i], "ext", n.res_ext_grid.p_mw.values)
v,_,_,_,_ = maxviol(246.30); print("at 246.30 max viol", v.max(), np.argmax(v))
v,_,_,_,_ = maxviol(250.0); print("at 250 max viol", v.max())
# refine bisection using pandapower only
lo,hi=0.0,431.0
for _ in range(30):
    mid=(lo+hi)/2
    v,_,_,_,_=maxviol(mid)
    if v.max()<=1e-9: lo=mid
    else: hi=mid
print("bisect D*", lo, hi)