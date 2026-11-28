import pandapower as pp, inspect
import pandapower.run as run
print(run.__file__)
print([x for x in dir(run) if 'dc' in x.lower() or 'rundc' in x.lower()])
print(inspect.getsource(run.rundcpp)[:3000])
