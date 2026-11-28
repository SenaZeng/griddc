import pandapower as pp, inspect
from pandapower import run
print(inspect.getsource(run.rundcpp)[3000:6000])
