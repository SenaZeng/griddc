import sys, subprocess
r=subprocess.run([sys.executable,'solve.py'],capture_output=True,text=True)
print(r.stdout); print(r.stderr[-2000:] if r.stderr else '')
print(open('answer.json').read())