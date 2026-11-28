import pandapower as pp, inspect
from pandapower.pypower import makeBdc, dcpf, Bdc, pfsoln
print(inspect.getsource(makeBdc))
print('---')
print(inspect.getsource(dcpf))