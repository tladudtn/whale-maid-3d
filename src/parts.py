"""파츠 목록: 파일 이름·표시 이름·분류·회전축. 오브젝트 하나 = 닫힌 메시"""
import hashlib
import os
import pickle

import acc
import body
import drawers
import face
import hair
import outfit
from geo import *
from body import B

NECK = B(CX, 330, 850)


def _cached(name, fn, *files):
    """오래 걸리는 몸은 소스가 바뀌었을 때만 다시 만듦"""
    k = hashlib.md5(b''.join(open('src/' + f, 'rb').read() for f in files) + f'{HEADS}{WIDE}{DETAIL}'.encode()).hexdigest()
    p = f'build/cache_{name}_{k}.pkl'
    if not os.path.exists(p):
        pickle.dump(fn(), open(p, 'wb'))
    return pickle.load(open(p, 'rb'))


def build():
    P = face.build()
    d = lambda id, file, label, cat, meshes, pivot=(0, 0, 0), head=False: dict(id=id, file=file, label=label, cat=cat, meshes=meshes, pivot=pivot, head=head)
    H_ = dict(pivot=NECK, head=True); F = hair.front_pieces()
    return [
        d('base', 'body', '몸·속바지', '몸', [_cached('worn', lambda: drawers.wear(_cached('body', body.body, 'body.py', 'geo.py')), 'body.py', 'geo.py', 'drawers.py', 'solid.py', 'acc.py', 'lattice.py')]), d('tail', 'tail', '꼬리', '몸', body.tail(), pivot=body.TAIL_ROOT), d('ears', 'fin_ears', '지느러미 귀', '몸', acc.fins(), **H_),
        d('face', 'face', '얼굴·목', '얼굴', P['head'], **H_), d('eyeWhite', 'eye_white', '흰자', '얼굴', P['eye_white'], **H_), d('iris', 'eye_iris', '눈동자', '얼굴', P['iris'], **H_),
        d('lashes', 'eyelashes', '속눈썹', '얼굴', P['lash'], **H_), d('brows', 'eyebrows', '눈썹', '얼굴', P['brow'], **H_), d('mouth', 'mouth', '입', '얼굴', P['mouth'], **H_),
        d('bangC', 'hair_bangs_C', '앞머리 가운데', '머리카락', F['bangC'], **H_), d('bangL', 'hair_bangs_L', '앞머리 L', '머리카락', F['bangL'], **H_), d('bangR', 'hair_bangs_R', '앞머리 R', '머리카락', F['bangR'], **H_),
        d('sideL', 'hair_sidelock_L', '구레나룻 L', '머리카락', F['sideL'], **H_), d('sideR', 'hair_sidelock_R', '구레나룻 R', '머리카락', F['sideR'], **H_), d('ahoge', 'hair_ahoge', '바보털', '머리카락', hair.ahoge(), **H_),
        d('hairBack', 'hair_back', '뒷머리', '머리카락', hair.back_piece(), **H_),
        d('dress', 'outfit_dress', '원피스', '의상', outfit.dress()), d('apron', 'outfit_apron', '앞치마·벨트', '의상', outfit.apron()),
        d('socks', 'outfit_socks', '양말', '의상', outfit.socks()), d('shoes', 'outfit_shoes', '구두', '의상', outfit.shoes()),
        d('headdress', 'acc_headband', '머리띠·머리 리본', '장신구', acc.headband(), **H_), d('chest', 'acc_chest_ribbon', '가슴 리본·브로치', '장신구', outfit.chest_ribbon()),
        d('skirtRibbons', 'acc_skirt_ribbons', '치마 리본', '장신구', outfit.skirt_ribbons()),
    ]
