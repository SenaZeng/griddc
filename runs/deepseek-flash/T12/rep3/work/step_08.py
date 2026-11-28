import inspect
from pandapower.pypower.makeBdc import makeBdc
print(inspect.signature(makeBdc)); print(inspect.getsource(makeBdc)[:3000])
