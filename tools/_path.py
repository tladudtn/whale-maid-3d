"""src, checks, tools 의 모듈을 서로 불러올 수 있게 함"""
import os
import sys

_R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [p for p in (f'{_R}/src', f'{_R}/checks', f'{_R}/tools') if p not in sys.path]
