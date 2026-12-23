// 파일 하나짜리 페이지(내려받아 여는 뷰어)용: 데이터가 페이지 안에 들어 있음
import { gunzipSync } from 'three/addons/libs/fflate.module.js';
import packed from '../build/page/model.bin';
import moves from '../build/page/motion.bin';
export const read = async () => [gunzipSync(packed).buffer, gunzipSync(moves)];
