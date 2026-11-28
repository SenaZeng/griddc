import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx, time
net = pp.from_json('network.json')
NB=24; NL=len(net.line); NT=len(net.trafo); NBR=NL+NT

def build(skip=None):
    netc = copy.deepcopy(net)
    netc.load['p_mw']=0.0; netc.gen['p_mw']=0.0; netc.sgen['p_mw']=0.0
    if skip is not None:
        kind,idx=skip
        (netc.line if kind=='line' else netc.trafo).at[idx,'in_service']=False
    for b in range(NB):
        pp.create_sgen(netc, bus=b, p_mw=0.0, q_mvar=0.0, name=f'probe{b}')
    netc.sgen.index = pd.RangeIndex(len(netc.sgen))
    probe = np.arange(len(netc.sgen)-NB, len(netc.sgen))
    return netc, probe

def get_A(skip=None):
    netc, probe = build(skip)
    A=np.zeros((NBR,NB))
    for b in range(NB):
        netc.sgen.loc[probe[b],'p_mw']=1.0
        pp.rundcpp(netc, numba=False)
        A[:,b]=np.concatenate([netc.res_line.p_from_mw.values, netc.res_trafo.p_hv_mw.values])
        netc.sgen.loc[probe[b],'p_mw']=0.0
    return A

branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
t=time.time()
As={'base':np.load('A_base.npy')}
for k,br in enumerate(branches):
    As[br]=get_A(br)
print('time',time.time()-t, len(As))
import pickle
pickle.dump({(k if isinstance(k,str) else k):v for k,v in As.items()}, open('As.pkl','wb'))
