import inspect
from pandapower.pypower.makeBdc import makeBdc
src = inspect.getsource(makeBdc)
print(src[-1500:])