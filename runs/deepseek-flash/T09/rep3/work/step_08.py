import inspect
from pandapower.pypower.makePTDF import makePTDF
print(inspect.signature(makePTDF))
print(inspect.getsource(makePTDF)[:3000])
