import inspect, pandapower.powerflow as pf
print(inspect.getsource(pf._run_dc_pf)[:12000])
