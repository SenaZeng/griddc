import pandapower as pp, inspect
print(inspect.signature(pp.rundcpp))
print(pp.rundcpp.__doc__[:2000])