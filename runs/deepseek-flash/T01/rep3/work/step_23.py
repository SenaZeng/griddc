import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())
