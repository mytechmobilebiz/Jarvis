import sys
sys.argv = [sys.argv[0]] + sys.argv[1:]
root, name, mode = sys.argv[1], sys.argv[2], sys.argv[3]
src = open('/home/user/rebuild/skr4-groups-paths/mut.py').read().replace('\nmain()\n', '\n')
ns = {}
exec(src, ns)
f, old, new = ns['MUTANTS'][name]
p = root + '/command-center/backend/' + f
t = open(p).read()
if mode == 'on':
    assert t.count(old) == 1, t.count(old); open(p, 'w').write(t.replace(old, new))
else:
    assert t.count(new) == 1; open(p, 'w').write(t.replace(new, old))
print(name, mode)
