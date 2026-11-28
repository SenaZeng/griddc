import pandapower as pp, inspect
import pandapower.pf.powerflow as pfp
import pandapower.pf.run as run
# print source of _powerflow maybe in run module
print(inspect.getsource(run._powerflow))