// 모델 데이터 읽기
//   model/model.json     glTF 2.0 (파츠, 재질, 뼈, 표정, 동작 목록). files 에 읽을 파일과 크기가 적혀 있음
//   model/*.b64.txt      파츠 묶음마다 하나인 glTF 버퍼. 정점·면 배열을 압축 없이 base64 로 적은 글
//   model/motion.b64.txt 동작의 뼈 회전 표
//   model/*.png          그림
const DIR = 'model/';

// 파일 하나를 읽으면서 받은 만큼 grow 로 알림. 실패하면 한 번 더 시도
async function get(name, grow) {
  for (let turn = 0; ; turn++) {
    let got = 0;
    try {
      const r = await fetch(DIR + name);
      if (!r.ok) throw new Error(name + ': ' + r.status);
      if (!r.body) { const b = await r.blob(); grow(b.size); return b; }
      const reader = r.body.getReader(), parts = [];
      for (;;) {
        const { done, value } = await reader.read();
        if (done) return new Blob(parts, { type: name.endsWith('.png') ? 'image/png' : 'text/plain' });
        parts.push(value); got += value.length; grow(value.length);
      }
    } catch (e) {
      grow(-got);
      if (turn) throw e;
    }
  }
}

function bytes(text) {
  text = text.trim();
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
  const s = atob(text), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  return a;
}

// progress(0~1): 받은 비율
export async function read(progress = () => {}) {
  const json = JSON.parse(await (await get('model.json', () => {})).text());
  const { files } = json, total = Object.values(files).reduce((a, b) => a + b, 0);
  let sum = 0;
  const grow = (n) => { sum += n; progress(Math.min(1, sum / total)); };
  const load = async (name) => bytes(await (await get(name, grow)).text());
  const [motion, buffers] = await Promise.all([
    load('motion.b64.txt'),
    Promise.all(json.buffers.map(async (b) => (await load(b.uri)).buffer)),
    Promise.all(json.images.map(async (im) => { im.uri = URL.createObjectURL(await get(im.uri, grow)); })),
  ]);
  return [{ json, buffers }, motion];
}
