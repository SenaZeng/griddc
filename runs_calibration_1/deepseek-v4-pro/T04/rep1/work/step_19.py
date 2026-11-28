import pandapower.powerflow as pfm, inspect
print(pfm._pd2ppc)
print(inspect.getsource(pfm._pd2ppc)[:2000])