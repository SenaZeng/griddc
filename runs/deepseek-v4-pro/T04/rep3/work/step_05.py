import pandapower as pp
import pandas as pd
print([x for x in dir(pp) if 'PTDF' in x.upper() or 'ptdf' in x])
print([x for x in dir(pp) if 'make' in x])
import pandapower.pypower.makeBdc as mb
print(dir(mb))
