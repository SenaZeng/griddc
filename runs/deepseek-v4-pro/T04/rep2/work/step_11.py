import pandapower as pp, inspect
from pandapower import run
src=inspect.getsource(run._powerflow)
print(src[:5000])
