import pandapower as pp
print(pp.__version__)
import pandapower.pypower as ppb
print([x for x in dir(ppb) if 'Bdc' in x or 'ppc' in x.lower()][:40])
print([x for x in dir(pp) if 'ppc' in x.lower()])
print([x for x in dir(pp) if 'dc' in x.lower()])
