import shutil, json
# keep a clean copy of the solving script
shutil.copy('step_02.py','solve.py')
shutil.copy('step_03.py','verify.py')
print(open('answer.json').read())