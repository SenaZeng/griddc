import pandapower as pp
import numpy as np
net = pp.from_json('network.json')
print('pandapower version', pp.__version__)
# Try pypower import
try:
    import pandapower.pypower as pypower
    print('pypower ok', dir(pypower)[:30])
except Exception as e:
    print('pypower import fail', e)
try:
    from pandapower.pf.makeBdc import makeBdc
    print('makeBdc import ok')
except Exception as e:
    print('makeBdc fail', e)
try:
    from pandapower.pypower.makeBdc import makeBdc
    print('pypower makeBdc ok')
except Exception as e:
    print('pypower makeBdc fail', e)
try:
    from pandapower.pypower.makeB import makeB
    print('makeB ok')
except Exception as e:
    print('makeB fail', e)
try:
    from pandapower.pypower.idx_bus import *
    print('idx_bus ok')
except Exception as e:
    print('idx_bus fail', e)
