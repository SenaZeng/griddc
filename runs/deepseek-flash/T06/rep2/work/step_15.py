code = r'''
import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json'); lim=pd.read_csv('limits.csv')
net.line['max_i_ka']=9999.
pp.rundcpp(net)
rows=[]
for _,r in lim.iterrows():
    k,ix=r.branch_id.rsplit('_',1); ix=int(ix)
    f = net.res_line.at[ix,'p_from_mw'] if k=='line' else net.res_trafo.at[ix,'p_hv_mw']
    rows.append((r.branch_id, abs(f), r.normal_mw, r.normal_mw/abs(f), r.emergency_mw/abs(f)))
df=pd.DataFrame(rows, columns=['id','f_orig','normal','r_n','r_e'])
pd.set_option('display.width',200)
print(df.to_string())
print('ext grid', net.res_ext_grid.p_mw.values, 'sum gen', net.res_gen.p_mw.sum(), 'sum sgen', net.res_sgen.p_mw.sum(), 'load', net.load.p_mw.sum())
'''
open('step_h.py','w').write(code)
exec(compile(code,'s','exec'))
