import pandapower as pp, inspect
print(inspect.signature(pp.rundcpp))
print(inspect.getsource(pp.rundcpp)[:1200])
