import subprocess
code = open('verify.py').read().replace("idx=int(r.gen_id.split('_')[1])","idx=int(r.gen_id.split('_')[-1])")
open('verify.py','w').write(code)
r=subprocess.run(['python','verify.py'],capture_output=True,text=True); print(r.stdout, r.stderr[-2000:])
