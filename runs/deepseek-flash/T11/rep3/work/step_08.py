import pandapower as pp, numpy as np, pandas as pd, json, time

NB = 24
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
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_from_mw.values])

net, aux_sgen, aux_load = build_base()
t0 = time.time()
PTDF = np.zeros((38, NB))
for b in range(NB):
    net.sgen.loc[:, 'p_mw'] = 0.0
    net.sgen.loc[aux_sgen[b], 'p_mw'] = 1.0
    PTDF[:, b] = flows(net)
print('time for 24 runs', time.time()-t0)
np.save('ptdf_base.npy', PTDF)
print(np.round(PTDF[:6,:8],3))
print('col slack check', np.abs(PTDF[:,12]).max())
