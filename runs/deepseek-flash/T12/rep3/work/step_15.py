import pandapower as pp, numpy as np, copy
net=pp.from_json('network.json')
print(net.keys() if hasattr(net,'keys') else '')
n1=pp.from_json('network.json'); pp.rundcpp(n1)
print('nbus fresh',n1._ppc['bus'].shape, n1._ppc['bus'][:,1])
n2=pp.from_json('network.json'); n2._ppc=None
try:
    pp.rundcpp(n2); print('nbus noppc',n2._ppc['bus'].shape, n2._ppc['bus'][:,1])
except Exception as e: print('err',e)
print(np.abs(n1.res_line.p_from_mw.values-n2.res_line.p_from_mw.values).max())
