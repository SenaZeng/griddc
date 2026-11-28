import pandapower, pkgutil, inspect
import pandapower.pypower as pyp
print(dir(pyp))
try:
 from pandapower.pypower.makePTDF import makePTDF
 print(inspect.signature(makePTDF))
 print(inspect.getsource(makePTDF)[:3000])
except Exception as e: print(e)
import pandapower.powerflow as pf
print([x for x in dir(pf) if 'ptdf' in x.lower() or 'dc' in x.lower()])
