import pandapower as pp, numpy as np, pandas as pd, json, time

NB = 24
net0 = pp.from_json('network.json')
print(net0.trafo[['hv_bus','lv_bus']].to_string())

def build_base():
    net = pp.from_json('network.json')
    for b in range(NB):
        pp.create_sgen(net, b, p_mw=0.0, q_mvar=0.0, name=f'aux{b}')
    aux_sgen = list(net.sgen.index[-NB:])
    pp.create_load(net, 12, p_mw=1.0, q_mvar=0.0, name='auxslack')
    aux_load = net.load.index[-1]
    net.load['p_mw'] = 0.0; net.load.loc[aux_load,'p_mw'] = 1.0
    net.gen['p_mw'] = 0.0
    net.sgen['p_mw'] = 0.0
    return net, aux_sgen, aux_load

def flows(net):
    pp.rundcpp(net)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

net, aux_sgen, aux_load = build_base()
lim = pd.read_csv('limits.csv')
# branch order & orientation check
from_b = list(net.line.from_bus)+list(net.trafo.hv_bus)
to_b   = list(net.line.to_bus)+list(net.trafo.lv_bus)
print('orient match', (np.array(from_b)==lim.from_bus.values).all(), (np.array(to_b)==lim.to_bus.values).all())

t0=time.time()
PTDF = np.zeros((38, NB))
for b in range(NB):
    net.sgen['p_mw'] = 0.0
    net.sgen.loc[aux_sgen[b], 'p_mw'] = 1.0
    PTDF[:, b] = flows(net)
print('time', time.time()-t0)
print('slack col max', np.abs(PTDF[:,12]).max())
np.save('ptdf_base.npy', PTDF)

# validate: random balanced injections vs direct rundcpp on the real net
rng = np.random.default_rng(0)
inj = rng.normal(size=NB); inj -= inj.mean()
pred = PTDF @ inj
net2 = pp.from_json('network.json')
net2.load['p_mw'] = 0.0; net2.gen['p_mw']=0.0; net2.sgen['p_mw']=0.0
for b in range(NB):
    if inj[b] > 0: pp.create_sgen(net2, b, p_mw=inj[b])
    else: pp.create_load(net2, b, p_mw=-inj[b])
pp.rundcpp(net2)
real = np.concatenate([net2.res_line.p_from_mw.values, net2.res_trafo.p_hv_mw.values])
print('max err', np.abs(pred-real).max())
print('ext grid p', net2.res_ext_grid.p_mw.values)
