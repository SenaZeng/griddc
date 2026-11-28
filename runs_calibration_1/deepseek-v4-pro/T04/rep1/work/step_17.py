import pandapower.powerflow as pfm, inspect
src=inspect.getsource(pfm)
for line in src.splitlines():
    if '_powerflow' in line or 'def _powerflow' in line:
        print(line)