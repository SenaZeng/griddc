import inspect
from pandapower.pypower import makeBdc
print(inspect.signature(makeBdc.makeBdc))
print(inspect.getsource(makeBdc.makeBdc)[:1500])