import subprocess, sys
res=subprocess.run([sys.executable, 'solve.py'], capture_output=True, text=True)
print('stdout:', res.stdout)
print('stderr:', res.stderr)
print('returncode:', res.returncode)