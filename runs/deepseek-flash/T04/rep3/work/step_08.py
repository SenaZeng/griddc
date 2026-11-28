import pandapower as pp, numpy as np, pandas as pd, networkx as nx, copy
net = pp.from_json('network.json')
NB=len(net.bus); NL=len(net.line); NT=len(net.trafo); NBR=NL+NT

def make_base(skip=None):
    netc = copy.deepcopy(net)
    netc.load['p_mw']=0.0
    netc.gen['p_mw']=0.0
    netc.sgen['p_mw']=0.0
    # remove all existing sgen/gen contributions? sgen p=0 fine; gen p=0 fine
    if skip is not None:
        kind,idx=skip
        if kind=='line': netc.line.at[idx,'in_service']=False
        else: netc.trafo.at[idx,'in_service']=False
    # add probe sgens
    for b in range(NB):
        pp.create_sgen(netc, bus=b, p_mw=0.0, q_mvar=0.0, name=f'probe{b}')
    netc.sgen.index = pd.RangeIndex(len(netc.sgen))
    return netc, np.arange(len(netc.sgen)-NB, len(netc.sgen))

def get_A(skip=None, base=None):
    netc, probe = (make_base(skip) if base is None else (base[0], base[1]))
    A=np.zeros((NBR,NB))
    for b in range(NB):
        netc.sgen.loc[probe[b],'p_mw']=1.0
        pp.rundcpp(netc, numba=False)
        f=np.concatenate([netc.res_line.p_mw.values, netc.res_trafo.p_mw.values])
        A[:,b]=f
        netc.sgen.loc[probe[b],'p_mw']=0.0
    return A, netc

base=make_base()
A,netc = get_A(base=base)
np.save('A_base.npy', A)
print(A.shape)
# check: zero-injection base flow
pp.rundcpp(netc)
print('zero flow max', max(abs(netc.res_line.p_mw).max(), abs(netc.res_trafo.p_mw).max()))
print(A[:3,:5])
