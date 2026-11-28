import pandapower as pp
print([x for x in dir(pp) if 'ptdf' in x.lower() or 'dc' in x.lower()])
import pandapower.networks as nw
print('version', pp.__version__)