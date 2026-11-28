import pandapower as pp, inspect, os
import pandapower.powerflow as pf
print(inspect.getsource(pp.rundcpp))
print('--- files in pandapower/pf ---')
print(os.listdir(os.path.dirname(pf.__file__)))