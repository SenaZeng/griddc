import subprocess
r=subprocess.run(['python','solve.py'],capture_output=True,text=True)
print(r.stdout); print(r.stderr)