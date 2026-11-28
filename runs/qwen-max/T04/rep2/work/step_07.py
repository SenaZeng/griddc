import inspect
from pandapower.pypower import makeBdc
src = inspect.getsource(makeBdc.makeBdc)
print(src[-800:])