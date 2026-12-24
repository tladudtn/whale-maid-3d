"""고치는 파츠만 다시 만들어 빠르게 보기 (나머지는 build/parts.pkl 그대로). python tools/prev.py hairBack,bangC [--slim]
-> build/prev.pkl (면 줄이기 전), build/prev.glb. --slim: 고친 파츠의 면도 줄여 build/prev_slim.pkl 에 저장
보기: python tools/look.py a.png 뒷머리 --glb=build/prev.glb  /  칸 보기: python tools/grid.py build/prev_slim.pkl hairBack b.png
몸(base)은 오래 걸려서 뺌. ./make.sh 로 만들 것"""
import _path
import functools, pickle, sys, time
import acc, body, build, face, glb, hair, lattice, mats, outfit, rig, slim, solid
from geo import *

front = functools.lru_cache(hair.front_pieces); head = functools.lru_cache(face.build)
MAKE = {**{k: (lambda k=k: front()[k]) for k in ('bangC', 'bangL', 'bangR', 'sideL', 'sideR')}, 'ahoge': hair.ahoge, 'hairBack': hair.back_piece, 'ears': acc.fins, 'tail': body.tail, 'headdress': acc.headband,
        'dress': outfit.dress, 'apron': outfit.apron, 'socks': outfit.socks, 'shoes': outfit.shoes, 'chest': outfit.chest_ribbon, 'skirtRibbons': outfit.skirt_ribbons,
        **{k: (lambda n=n: head()[n]) for k, n in dict(face='head', eyeWhite='eye_white', iris='iris', lashes='lash', brows='brow', mouth='mouth').items()}}

if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('-')]; ids = a[0].split(',') if a else []; t = time.time()
    if not ids or set(ids) - set(MAKE): raise SystemExit('파츠 이름: ' + ' '.join(MAKE))
    P = pickle.load(open('build/parts.pkl', 'rb'))
    for p in P:
        if p['id'] in ids:
            M = MAKE[p['id']](); p['meshes'] = [m if p['cat'] == '얼굴' or getattr(m, 'lat', None) else solid.tidy_ok(m, .0012) for m in M]
            for m in p['meshes']: m.nrm = normals(m) if m.nrm is None else m.nrm
            print(p['id'], f"{sum(len(m.tri()) for m in p['meshes']):,}", '삼각형', round(time.time() - t, 1), '초', flush=True)
    K = rig.Skin(); K.bind(P); build.shade(P, K, rays=48, only=set(ids)); MT = mats.table()
    q, _ = glb.export(P, MT, 'preview', quant=True); open('build/prev.glb', 'wb').write(q); pickle.dump(P, open('build/prev.pkl', 'wb'))
    if '--slim' in sys.argv:
        PO = np.load('data/slim_pose.npy').astype(float)
        for p in P:
            if p['id'] in ids:
                for i, m in enumerate(p['meshes']):
                    t1 = time.time(); s = slim.looseness(m, p['id'], 'web'); r, st = lattice.shrink(m, 'web', s, poses=PO, mats=MT) if getattr(m, 'lat', None) else slim.slim(m, 'web', s, poses=PO, mats=MT, hold=slim.seen(m, p['id'])); p['meshes'][i] = r; print(m.name, '삼각형 %d -> %d' % st['면'], '%.1f초' % (time.time() - t1), flush=True)
                    if '-v' in sys.argv: [print('   ', *x) for x in st.get('조각', ())]
        pickle.dump(P, open('build/prev_slim.pkl', 'wb'))
    print('완료', round(time.time() - t, 1), '초')
