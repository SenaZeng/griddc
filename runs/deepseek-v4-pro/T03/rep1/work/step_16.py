import pandapower as pp
import pandapower.pypower as pyp
print([x for x in dir(pyp) if 'makeB' in x or 'dc' in x.lower()])
print([x for x in dir(pp) if 'ptdf' in x.lower() or 'makeB' in x.lower()])
import pandapower.pd2ppc as pd2ppc
print([x for x in dir(pd2ppc) if 'ppc' in x.lower() or 'pd2' in x.lower()])
