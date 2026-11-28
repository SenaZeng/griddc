import pandapower as pp, numpy as np
import pandapower.pypower.idx_bus as ib
print([ (k,getattr(ib,k)) for k in dir(ib) if k.isupper()])
import pandapower.pypower.idx_brch as ibc
print([ (k,getattr(ibc,k)) for k in dir(ibc) if k.isupper()][:40])
