import warnings, pandapower as pp, pandas as pd
warnings.filterwarnings('ignore')
import importlib.util, sys
src = open('solve.py').read().split('cases = ')[0]
ns={}
exec(src, ns)
build=ns['build']; connected=ns['connected']
for ko in ['line_0','trafo_0']:
    n,_,_ = build(ko)
    print(ko)
    print(n.trafo[['hv_bus','lv_bus','in_service']])
    print(n.line[['from_bus','to_bus','in_service']].head(3))
