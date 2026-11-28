import subprocess, sys
r = subprocess.run([sys.executable,'solve.py'], capture_output=True, text=True)
print(r.stdout); print(r.stderr)
print(open('answer.json').read())