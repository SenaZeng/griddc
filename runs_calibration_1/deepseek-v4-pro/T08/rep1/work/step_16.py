import pandapower as pp, pandas as pd, numpy as np, json

P=103.09577864583304
d=np.array([0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,11.2196599,25.31890365,25.31890365,0.,0.,0.,0.,0.])
r=np.array([0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,0.,15.4643668,15.4643668,15.4643668,15.4643668,0.])
h=pd.read_csv('load_profile.csv')['h'].values
L=pd.read_csv('limits.csv').normal_mw.values
gens=pd.read_csv('generators.csv')
p=P-d+r
# Check storage constraints
C=np.cumsum(d); R=np.cumsum(r)
for t in range(24):
    lhs=0 if t<4 else C[t-4]
    if not (lhs-1e-7 <= R[t] <= C[t]+1e-7):
        print('storage violation', t+1, lhs, R[t], C[t])
print('final C,R', C[-1], R[-1])
# full DC for all hours
max_viol=0; max_unit=0
for ti in range(24):
    net=pp.from_json('network.json')
    sum_max=gens.p_max_mw.sum()
    total_load=h[ti]*net.load.p_mw.sum()+p[ti]
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _,row in gens.iterrows():
        out=row.p_max_mw/sum_max*total_load
        max_unit=max(max_unit, out-row.p_max_mw)
        pp.create_sgen(net, row.bus, p_mw=out, name=row.gen_id)
    net.load['p_mw']=net.load['p_mw']*h[ti]
    pp.create_load(net,22,p_mw=p[ti],name='dc')
    pp.rundcpp(net)
    flows=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    viol=(np.abs(flows)-L).max()
    max_viol=max(max_viol, viol)
print('max line limit violation (positive means bad)', max_viol)
print('max gen over max', max_unit)
print('all generation max check done')
