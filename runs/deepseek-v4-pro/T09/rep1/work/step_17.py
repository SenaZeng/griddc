import pandapower as pp
import pandas as pd, numpy as np
net=pp.from_json('network.json')
print('sn_mva', net.sn_mva)
print('net keys', list(net.keys()))
print('has _pd2ppc_lookups?', hasattr(net,'_pd2ppc_lookups'))
print('bus vn', net.bus.vn_kv.values)
# Try build ppc
try:
    from pandapower.pd2ppc import _pd2ppc
    ppc, ppci = _pd2ppc(net)
    print('ppc keys', ppc.keys())
    print('baseMVA', ppc.get('baseMVA'))
    print('bus', ppc['bus'][:5])
    print('branch', ppc['branch'][:5])
except Exception as e:
    print('err', e)
