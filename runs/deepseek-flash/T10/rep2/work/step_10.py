import pandapower as pp, numpy as np, pandas as pd
def build_net():
    net = pp.from_json('network.json')
    net.load['p_mw']=0.0
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    net.shunt['p_mw']=0.0
    return net
net=build_net()
nb=len(net.bus)
H=np.zeros((len(net.line)+len(net.trafo), nb))
inj=10.0
for b in range(nb):
    net=build_net()
    pp.create_sgen(net, b, p_mw=inj, q_mvar=0.0)
    pp.rundcpp(net)
    f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
    H[:,b]=f/inj
np.save('H.npy',H)
print(np.round(H[:6,:8],3))
print(np.round(H[33:,:],3))
rng=np.random.default_rng(0)
p=rng.normal(size=nb); p-=p.mean()
net=build_net()
for b in range(nb):
    pp.create_sgen(net, b, p_mw=p[b], q_mvar=0.0)
pp.rundcpp(net)
f=np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('max err', np.abs(H@p-f).max(), 'max|f|', np.abs(f).max())
print('balance check', net.res_ext_grid.p_mw.values)
