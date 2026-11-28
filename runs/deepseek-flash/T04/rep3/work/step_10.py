import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx
net = pp.from_json('network.json')
NB=len(net.bus); NL=len(net.line); NT=len(net.trafo); NBR=NL+NT

def build(skip=None):
    netc = copy.deepcopy(net)
    netc.load['p_mw']=0.0
    netc.gen['p_mw']=0.0
    netc.sgen['p_mw']=0.0
    if skip is not None:
        kind,idx=skip
        (netc.line if kind=='line' else netc.trafo).at[idx,'in_service']=False
    for b in range(NB):
        pp.create_sgen(netc, bus=b, p_mw=0.0, q_mvar=0.0, name=f'probe{b}')
    netc.sgen.index = pd.RangeIndex(len(netc.sgen))
    probe = np.arange(len(netc.sgen)-NB, len(netc.sgen))
    return netc, probe

def flows(netc):
    pp.rundcpp(netc, numba=False)
    return np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])

def get_A(skip=None):
    netc, probe = build(skip)
    A=np.zeros((NBR,NB))
    for b in range(NB):
        netc.sgen.loc[probe[b],'p_mw']=1.0
        f=flows(netc); A[:,b]=f
        netc.sgen.loc[probe[b],'p_mw']=0.0
    return A

A=max if False else None
import time
t=time.time()
A0=get_A()
print('time',time.time()-t)
np.save('A_base.npy',A0)
print(A0.shape, abs(A0).max())
print(A0[:5,:4])
