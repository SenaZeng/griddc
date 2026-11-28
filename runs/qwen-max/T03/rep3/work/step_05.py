s = open('solve.py').read()
s = s.replace("f.append(float(net.res_hv_mw') if False else float(net.res_trafo.at[idx,'p_hv_mw']))",
              "f.append(float(net.res_trafo.at[idx,'p_hv_mw']))")
open('solve.py','w').write(s)
import subprocess
r = subprocess.run(['python','solve.py'], capture_output=True, text=True)
print(r.stdout)
print(r.stderr[-3000:] if r.stderr else '')