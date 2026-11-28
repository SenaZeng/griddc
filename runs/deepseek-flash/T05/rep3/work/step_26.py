s=open('solve.py').read()
s=s.replace("""        c = fb[b] - fa[b]; L = limit(b, k)
        if c > 1e-12:   Pmax = min(Pmax, ( L - fa[b])/c)
        elif c < -1e-12: Pmax = min(Pmax, (-L - fa[b])/c)""",
"""        c = (fb[b] - fa[b])/(P2 - P1); L = limit(b, k)
        if c > 1e-12:   Pmax = min(Pmax, ( L - fa[b])/c)
        elif c < -1e-12: Pmax = min(Pmax, (-L - fa[b])/c)""")
s=s.replace("        f = fa[b] + (fb[b]-fa[b])*Pmax","        f = fa[b] + (fb[b]-fa[b])/(P2-P1)*Pmax")
open('solve.py','w').write(s)
import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print('OUT:',r.stdout); print('ERR:',r.stderr[-1000:])
print(open('answer.json').read())