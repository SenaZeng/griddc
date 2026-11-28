import pandapower.pypower as pyp, inspect
import pandapower.pypower.dcpf as dcpf
print([x for x in dir(pyp) if 'rundc' in x.lower()])
print(inspect.getsource(pyp.rundcpf)[:3500])
