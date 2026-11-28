import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
orig_load=net.load.p_mw.copy(); P0=orig_load.sum(); Pmax=3405.0
# no extra sgen
def run_alt(h,D):
    net.load.p_mw=orig_load*h
    net.load.loc[net.load.bus==6,'p_mw'] += D
    total=P0*h+D
    alpha=total/Pmax
    net.gen.p_mw=net.gen.max_p_mw.values*alpha
    net.sgen.p_mw=net.sgen.max_p_mw.values*alpha
    pp.rundcpp(net,check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values]), net.res_ext_grid.p_mw.values[0]
f,slack=run_alt(0.48,232.4398792270531)
print('slack', slack, 'expected ext share', 197*(P0*0.48+232.4398792270531)/Pmax)
print('flows', f)
# previous at same hour from other model:
prev=np.array([   7.62918668,   -6.52725405,   36.87053407,   22.31896308,   28.47240231,
   25.26431423,  -12.59364492,    3.37330207,  -35.69130969, -152.467,
 -121.9791217,  -111.1643103,  -118.89796104,  -86.57726025, -104.08057609,
 -117.79801293,  -74.27806505, -178.10490825,   38.4359105,  -102.564753,
 -102.564753,    116.71412828, -147.2356485,    32.17667168,  -81.96811953,
  -65.26752897,  -26.90617495,  -26.90617495,  -26.60884016,  -26.60884016,
  -56.80352816,  -56.80352816,  -73.67935026,  116.71412828,   91.85518838,
  100.01686402,  113.62003292,  121.86172499])
print('diff max', np.max(np.abs(f-prev)))
