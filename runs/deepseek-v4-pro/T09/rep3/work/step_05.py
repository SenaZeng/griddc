import pandapower as pp
import pandapower.shortcircuit as sc
print([x for x in dir(pp) if 'ptdf' in x.lower() or 'dc' in x.lower()])
print(pp.makePTDF.__doc__ if hasattr(pp,'makePTDF') else 'no makePTDF')
