import inspect
from pandapower.pypower.makeB import makeB
print(inspect.signature(makeB))
print(inspect.getsource(makeB)[:1500])