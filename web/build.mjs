import { build } from 'esbuild';
import { copyFileSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'fs';
// node web/build.mjs          검사용 화면(out/lab.html)만
// node web/build.mjs page     뷰어 페이지(out/model.html)와 공유용 여러 파일(out/site)
// node web/build.mjs preview  MMD, VRM 미리보기 (build/mmdjs, build/vrmjs)
const at = (p) => new URL(p, import.meta.url).pathname;
// 파일 하나짜리 페이지에서는 데이터를 페이지 안에 넣음 (data.js 대신 data_inline.js)
const inline = { name: 'inline', setup(b) { b.onResolve({ filter: /^\.\/data\.js$/ }, () => ({ path: at('./data_inline.js') })); } };
const opt = { bundle: true, minify: true, format: 'esm', write: false, charset: 'utf8', loader: { '.bin': 'binary' }, legalComments: 'inline', target: 'es2022', plugins: [inline] };
const esc = (r) => r.outputFiles[0].text.replace(/<\/script/gi, '<\\/script').replace(/<!--/g, '<\\!--');
// three.js 의 MMD 물리는 강체의 회전 순서를 XYZ 로 읽지만 MMD 는 YXZ (Y 먼저). 기울어진 강체가 틀어져 처짐이 몇 도씩 달라지므로 고쳐서 묶음
const order = { name: 'mmd-order', setup(b) {
  b.onLoad({ filter: /MMDPhysics\.js$/ }, ({ path }) => {
    const a = 'thE.set( a[ 0 ], a[ 1 ], a[ 2 ] );', s = readFileSync(path, 'utf8'); if (s.split(a).length !== 2) throw new Error('MMDPhysics.js 에서 고칠 줄을 찾지 못함: ' + path);
    return { contents: s.replace(a, "thE.set( a[ 0 ], a[ 1 ], a[ 2 ], 'YXZ' );"), loader: 'js' };
  });
} };
if (process.argv[2] === 'preview') {
  // 라이브러리마다 맞는 three.js 판이 달라 이름을 바꿔 묶음 (package.json 의 three-160, three-180)
  for (const [dir, entry, three, head] of [['mmdjs', 'mmd.js', 'three-160', '<script src="/ammo.wasm.js"></script>'], ['vrmjs', 'vrm.js', 'three-180', '']]) {
    const out = at(`../build/${dir}/`); mkdirSync(out, { recursive: true });
    await build({ bundle: true, minify: true, format: 'esm', target: 'es2022', logLevel: 'error', alias: { three }, plugins: [order], entryPoints: [at('./preview/' + entry)], outfile: out + 'bundle.js' });
    writeFileSync(out + 'index.html', `<!DOCTYPE html><meta charset="utf-8"><body>${head}<script type="module" src="/bundle.js"></script>\n`);
  }
  for (const f of ['ammo.wasm.js', 'ammo.wasm.wasm']) copyFileSync(at('../node_modules/three-160/examples/jsm/libs/' + f), at('../build/mmdjs/' + f));
  console.log('미리보기 준비됨'); process.exit(0);
}
const lab = esc(await build({ ...opt, entryPoints: [at('./lab.js')] }));
writeFileSync(at('../out/lab.html'), '<!DOCTYPE html><meta charset="utf-8"><body><script type="module">' + lab + '</script>');
if (process.argv[2] === 'page') {
  const js = esc(await build({ ...opt, entryPoints: [at('./app.js')] }));
  const tpl = readFileSync(at('./template.html'), 'utf8'), html = tpl.replace('/*BUNDLE*/', () => js);
  writeFileSync(at('../out/model.html'), html);
  writeFileSync(at('../out/model-csp.html'), html.replace('<meta charset="utf-8">', `<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; connect-src 'none'">`));
  console.log('page', (html.length / 1e6).toFixed(2), 'MB');
  // 공유용 페이지: 작은 파일 여러 개 (out/site). 코드는 줄이지 않고 그대로, three.js 는 쓰는 것만 모아 함께 둠
  const site = at('../out/site/'); rmSync(site + 'js', { recursive: true, force: true }); mkdirSync(site + 'js', { recursive: true });
  const own = ['app.js', 'data.js', 'model.js', 'rig.js', 'toon.js'], names = new Set();
  for (const f of own) {
    const s = readFileSync(at('./' + f), 'utf8'); for (const m of s.matchAll(/\bTHREE\.([A-Za-z_]\w*)/g)) names.add(m[1]);
    writeFileSync(site + 'js/' + f, s.replace(/from 'three(\/addons\/[^']*)?'/g, "from './three.js'"));
  }
  const version = JSON.parse(readFileSync(at('../node_modules/three/package.json'), 'utf8')).version;
  const lib = await build({ bundle: true, minify: true, format: 'esm', write: false, charset: 'utf8', legalComments: 'none', target: 'es2022',
    banner: { js: `/* three.js r${version.split('.')[1]} (npm three@${version}) + OrbitControls + GLTFLoader. MIT License, Copyright 2010-2026 Three.js Authors, https://threejs.org/license */` },
    stdin: { resolveDir: at('.'), contents: `export { ${[...names].sort().join(', ')} } from 'three';\nexport { OrbitControls } from 'three/addons/controls/OrbitControls.js';\nexport { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';` } });
  writeFileSync(site + 'js/three.js', lib.outputFiles[0].text);
  const find = '파란 머리에 고래 지느러미 귀와 꼬리가 있는 메이드 캐릭터를 돌려 보는 3D 모델 뷰어입니다. 파츠를 하나씩 켜고 끄거나 분해해서 볼 수 있고, 걷기·춤 같은 동작과 표정, 손 모양을 고를 수 있습니다. 삼면도 보기, 외곽선, 와이어프레임, 머리 크기 조절이 있습니다. chibi whale maid 3D character viewer, SD 캐릭터, three.js.';
  writeFileSync(site + 'index.html', tpl.replace(/(<title>[^<]*<\/title>)/, `$1\n<meta name="claude:search" content="${find}">`)
    .replace('<script type="module">/*BUNDLE*/</script>', '<script type="module" src="js/app.js"></script>'));
  console.log('site js', own.length + 1, 'files, three.js', (lib.outputFiles[0].text.length / 1e6).toFixed(2), 'MB,', names.size, 'names');
}
