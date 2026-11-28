from pandapower.pypower.idx_bus import *
import pandapower.pypower.idx_bus as ib
for name in dir(ib):
    if name.isupper() and isinstance(getattr(ib,name),int):
        print(name, getattr(ib,name))
