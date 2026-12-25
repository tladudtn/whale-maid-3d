"""VRChat 판의 흔들리는 뼈를 크게 뒤집어 놓고 2초 안에 제자리로 돌아오는지. 충돌 공의 안쪽에 갇히면 영영 못 돌아옴 (치마 뒷자락이 꼬리 안쪽으로 접힌 채 멈춘 적이 있음).
모델을 읽은 뒤에 몸을 돌리는 웹 뷰어, VRChat 에서 다른 사람이 잡아당겼다 놓을 때 생기는 일. python checks/settle.py [vrm 파일]"""
import _path
import sys
import human, rig
from vrmview import VRM

FAR = 4                                                      # px: 이보다 멀리 있으면 못 돌아온 것
HOW = [i * 3.14159 / 6 for i in range(1, 12)] + [f'q{i}' for i in range(24)]      # 몸을 순간에 돌린 각도 11가지, 뼈마다 아무 방향 24가지


if __name__ == '__main__':
    b = VRM(*sys.argv[1:2]); bad = {}; k = 1 / human.KV / rig.SXY; n = 0
    for h in HOW:
        r = b.pg.evaluate('([h, s]) => window.kick(h, s)', [h, 2.0]); n = len(r)
        for e, d in r.items():
            if d * k > FAR: bad.setdefault(e, []).append((h if isinstance(h, str) else f'{h * 57.3:.0f}도', round(d * k)))
    b.close(); print(f'사슬 {n}개를 {len(HOW)}가지로 뒤집음')
    for e, L in sorted(bad.items()): print(f'  {e}: {len(L)}번 (어떻게, 벗어난 px) {L[:4]}')
    print('못 돌아온 사슬', f'{len(bad)}개' if bad else '없음'); sys.exit(bool(bad))
