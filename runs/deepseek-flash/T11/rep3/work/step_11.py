import pandapower as pp, numpy as np, pandas as pd, time, json, os

NB=24; NBR=38
PTDF0 = np.load('ptdf_base.npy')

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

t0=time.time()
PTDFS = {}
for j in range(NBR):
    net, aux_sgen, aux_load = build_base()
    if j < 33:
        net.line.loc[j, 'in_service'] = False
    else:
        net.trafo.loc[j-33, 'in_service'] = False
    if hasattr(net, '_ppc'):
        try: net._ppc = None
        except Exception: pass
    M = np.zeros((NBR, NB))
    try:
        for b in range(NB):
            net.sgen['p_mw'] = 0.0
            net.sgen.loc[aux_sgen[b], 'p_mw'] = 1.0
            M[:, b] = flows(net)
        ok = True
    except Exception as e:
        ok = False
        print('fail', j, e)
    PTDFS[j] = M
    print(j, ok, np.abs(M).max())
print('time', time.time()-t0)
np.savez('ptdfs.npz', **{f'c{j}':PTDFS[j] for j in range(NBR)})
