"""모든 파일에 함께 들어가는 출처와 이용 조건, 모델 판 번호"""
VER = '5.6'                                                  # 읽어보기에 적히는 판 번호. 문서(CLAUDE.md, docs/history.md)와 같은지 checks/docs.py 가 봄
URL = 'https://creativecommons.org/licenses/by-nc-sa/4.0/'
KO = '캐릭터 원작: 上善无形 「溟月(밍웨)」, 메이드 디자인: ZipZipPipe — CC BY-NC-SA 4.0 (출처 표기·비상업·동일 조건). 3D 모델링: Claude (원본 삼면도를 바탕으로 새로 모델링). 동작 원본: Mesh2Motion·Quaternius (CC0). 표정 비율 참고: VRoid Studio 샘플 모델 (CC0).'
EN = 'Character: "溟月" by 上善无形. Maid design: ZipZipPipe. 3D model: made from the three-view sheet by Claude. Motions adapted from Mesh2Motion / Quaternius (CC0). Expression proportions measured on a VRoid Studio sample model (CC0). License: CC BY-NC-SA 4.0 ' + URL
PMX_JP = '\r\n'.join(['クジラメイド (Whale Maid) v4', '', '原作キャラクター：上善无形「溟月」', 'メイドデザイン：ZipZipPipe', '3Dモデル：三面図をもとに Claude が新規制作', '', 'ライセンス：CC BY-NC-SA 4.0（表示・非営利・継承）', URL,
                      '改変・再配布の際は上記クレジットの表示をお願いします。営利目的での利用はできません。'])
PMX_EN = '\r\n'.join(['Whale Maid v4', '', 'Original character: "溟月" by 上善无形', 'Maid design: ZipZipPipe', '3D model: made from the three-view sheet by Claude', '', 'License: CC BY-NC-SA 4.0', URL, 'Keep this credit when you modify or share the model. Non-commercial use only.'])
