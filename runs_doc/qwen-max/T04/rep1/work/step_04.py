for f in ['generators.csv','limits.csv','load_profile.csv']:
    print('===',f)
    print(open(f, encoding='utf-8').read())