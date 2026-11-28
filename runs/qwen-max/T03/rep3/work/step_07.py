code = '''
import pandapower as pp, pandas as pd, numpy as np, json
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
net.gen = net.gen.iloc[0:0]; net.sgen = net.sgen.iloc[0:0]; net.ext_grid = net.ext_grid.iloc[0:0]
net.load.q_mvar = 0
base = float(net.load.p_mw.sum()); S = float(gens.p_max_mw.sum())
for _,g in gens.iterrows(): pp.create_sgen(net, bus=int(g.bus), p_mw=0.0)
dc = pp.create_load(net, bus=1, p_mw=0.0)
pp.create_ext_grid(net, bus=0)   # different reference bus
P = 144.89807010990444
net.sgen.p_mw = gens.p_max_mw.values*(base+P)/S
net.load.at[dc,'p_mw'] = P
net.line.at[8,'in_service'] = False
pp.rundcpp(net, check_connectivity=False)
print('line_0 flow:', net.res_line.at[0,'p_from_mw'], 'emerg limit 168.529')
print('ext_grid p:', net.res_ext_grid.p_mw.values)
# full feasibility re-check with this reference
f = list(net.res_line.p_from_mw.values)+list(net.res_trafo.p_hv_mw.values)
em = list(limits.emergency_mw)
print('max ratio N-1 line_8:', max(abs(x)/l for x,l in zip(f,em)))
'''
open('verify.py','w').write(code)
import subprocess
r = subprocess.run(['python','verify.py'], capture_output=True, text=True)
print(r.stdout); print(r.stderr[-2000:] if r.stderr else '')
import json
json.dump({'value': 144.8981}, open('answer.json','w'))
print(open('answer.json').read())