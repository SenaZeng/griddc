code = open('solve1.py').read()
code = code.replace("return np.concatenate([net.res_line.p_mw.values, net.res_trafo.p_mw.values])",
                    "return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])")
open('solve1.py','w').write(code)
import subprocess
r=subprocess.run(['python','solve1.py'],capture_output=True,text=True)
print(r.stdout, r.stderr)
