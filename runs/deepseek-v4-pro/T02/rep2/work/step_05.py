import pandapower as pp, inspect
print([x for x in dir(pp) if 'PTDF' in x or 'ptdf' in x])
import pandapower.pypower as pyp
print([x for x in dir(pyp) if 'PTDF' in x or 'ptdf' in x or 'B' in x])
