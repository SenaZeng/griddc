import inspect, pandapower as pp
print(inspect.signature(pp.rundcpp))
print(pp.rundcpp.__doc__[:1000])