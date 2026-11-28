import inspect, pandapower as pp
from pandapower.pd2ppc import _pd2ppc
print(inspect.getsource(pp.rundcpp)) if False else None
import pandapower.rundc as rd
print(inspect.getsource(rd._rundcpp)[:4000])
