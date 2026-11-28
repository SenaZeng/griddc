import pandapower as pp, inspect, os
import pandapower.powerflow as pfm
print(pfm.__file__)
print(os.listdir(os.path.dirname(pfm.__file__)))
# Search for _powerflow
import subprocess, glob
for f in glob.glob('/env/lib/python3.11/site-packages/pandapower/**/*.py', recursive=True):
    try:
        txt=open(f).read()
    except: continue
    if 'def _powerflow' in txt:
        print(f)
