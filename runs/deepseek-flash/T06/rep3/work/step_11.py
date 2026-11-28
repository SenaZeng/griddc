code = open('solve2.py').read()
code = code.replace("        k,i=skip; net[k].at[i,'in_service']=False",
                    "        k,i=skip[0],skip[1]; net[k].at[i,'in_service']=False")
code = code.replace("    if not connected(br):","    if not connected(br[:2]):")
open('solve2.py','w').write(code)
import subprocess
r=subprocess.run(['python','solve2.py'],capture_output=True,text=True)
out=r.stdout
print(out[out.find('after normal'):], r.stderr[-3000:])
