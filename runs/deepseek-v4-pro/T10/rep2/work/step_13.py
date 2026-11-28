import pandapower as pp
import inspect
print(inspect.signature(pp.rundcpp))
print(pp.rundcpp.__doc__[:1000])