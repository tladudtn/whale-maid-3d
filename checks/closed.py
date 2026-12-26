"""닫힘 검사: 메시마다 구멍(면이 하나뿐인 변)이나 겹친 변(면이 셋 이상)이 없는지. python checks/closed.py [parts.pkl ...]"""
import _path
import pickle, sys
import audit

if __name__ == '__main__':
    for f in sys.argv[1:] or ('build/parts.pkl', 'build/light.pkl', 'build/lite.pkl'):
        P = pickle.load(open(f, 'rb')); M = [(p['id'], m) for p in P for m in p['meshes']]
        bad = [(i, m.name, e) for i, m in M for e in [audit.edges(audit.weld(m))] if e != (0, 0)]
        print(f, '메시', len(M), '삼각형', sum(len(m.tri()) for _, m in M), '점', sum(len(m.v) for _, m in M), '열린 메시', bad)
        print('   파츠별 삼각형:', ', '.join(f'{i} {k:,}' for k, i in sorted(((sum(len(m.tri()) for m in p['meshes']), p['id']) for p in P), reverse=True)))
