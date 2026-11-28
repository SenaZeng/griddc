import warnings, pandapower as pp, pandas as pd, numpy as np
warnings.filterwarnings('ignore')
src = open('solve.py').read().split('cases = ')[0]
ns={}
exec(src, ns)
build=ns['build']; br_ids=ns['br_ids']
for ko in br_ids:
    n,_,_ = build(ko)
    s = n.trafo[n.trafo.in_service]
    try:
        [int(x) for x in s.hv_bus]
    except Exception as e:
        print(ko, 'FAIL', e); print(s[['hv_bus','lv_bus','in_service']]); print(n.trafo.dtypes)
