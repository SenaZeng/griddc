import pandapower as pp, inspect
import pandapower.pf.run_newton_bfsw as rn
import pandapower.powerflow as pf
print(inspect.getsource(pp.rundcpp))
print('---')
print(inspect.getsource(pp.pf.run_dc_pf))
