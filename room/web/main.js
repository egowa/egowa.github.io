// egowa — 밤의 서재. 책장으로 둘러싼 모퉁이 책상. Blender에서 구운 방을 불러오고, 화면·LED·빗방울만 실시간으로 그린다.
//
// 성능 원칙
//  - 장면은 한 번만 그린다. 빗방울 유리가 비칠 바깥(도시+창 둘레)만 반 해상도로 따로 그리고, 유리가 화면에 없으면 건너뛴다.
//  - 후처리는 직접 짠 짧은 체인(장면 → 1/4 번짐 두 단 → 합성 한 번). EffectComposer·UnrealBloom을 쓰지 않는다.
//  - 해상도는 화면 그대로(최대 2배)에서 시작해, 정말 느릴 때만 한 단계씩 내린다(CSS 1픽셀 아래로는 안 내린다). 가만히 있으면 30fps로 쉰다.
//    글 목록(#list)이나 숨은 탭에서는 멈춘다.
//  - 모니터를 줌하면 글 목록은 3D 텍스처 대신 화면 위에 딱 맞춰 얹은 2D 캔버스에 기기 픽셀 그대로 그린다(늘 또렷하게).
//  - 방 형태는 meshopt로 압축하고, 그리기 호출은 프레임당 20회 안쪽.
import {
  WebGLRenderer, Scene, PerspectiveCamera, OrthographicCamera, Color, Vector2, Vector3, Box3, Ray, Frustum, Matrix4,
  Mesh, Points, BufferGeometry, Float32BufferAttribute, PlaneGeometry, MeshBasicMaterial, ShaderMaterial, PointsMaterial,
  TextureLoader, CanvasTexture, WebGLRenderTarget, HalfFloatType, SRGBColorSpace, NoColorSpace, RepeatWrapping,
  AdditiveBlending, NoToneMapping, MathUtils, Raycaster, LinearFilter, LoadingManager
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const $ = q => document.querySelector(q);
const root = document.documentElement;
const ASSETS = root.dataset.assets || 'assets/';
const posts = JSON.parse($('#posts-data').textContent);
const LINKS = JSON.parse(($('#links-data') || { textContent: '{}' }).textContent);
const BASE = root.dataset.base || 'https://egowa.github.io/posts/';
const href = p => p.u || BASE + encodeURIComponent(p.s) + '/';
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = MathUtils.clamp;

function webglOK() { try { return !!document.createElement('canvas').getContext('webgl2'); } catch (e) { return false; } }
let room = null, booting = null;
function goStatic(reason) { root.classList.add('static'); root.classList.remove('loading'); if (room) room.pause(); if (reason) console.info('static:', reason); }
function goRoom() {
  if (!webglOK()) return false;
  root.classList.remove('static');
  if (room) { room.resume(); return true; }
  if (!booting) booting = boot().then(r => { room = r; }).catch(e => { console.error(e); booting = null; goStatic('error'); noRoom('방을 불러오지 못했어요. 잠시 뒤 다시 눌러 보세요.'); });
  return true;
}
// 첫 화면 ↔ 기본 페이지(#list)는 새로 고치지 않고 오간다. 목록에 있는 동안 3D는 완전히 멈춘다.
// 주소만 바꾸는 일이라 막힌 환경(일부 미리보기 창 등)에서 실패해도 넘어간다
const setHash = h => { try { history.replaceState(null, '', h || location.pathname + location.search); } catch (e) {} };
// 방을 열 수 없을 때는 조용히 같은 목록을 다시 띄우지 말고 이유를 말한다
function noRoom(msg) {
  let n = $('#no-room');
  if (!n) { n = document.createElement('p'); n.id = 'no-room'; n.setAttribute('role', 'status'); $('#to-room').closest('nav').after(n); }
  n.textContent = msg;
}
$('#to-list').addEventListener('click', e => { e.preventDefault(); goStatic(); setHash('#list'); scrollTo(0, 0); });
$('#to-room').addEventListener('click', e => {
  // 첫 화면의 목록 모드에서는 새로 고치지 않고 방으로 돌아간다 (주소의 #list 여부와 상관없이)
  if (!root.classList.contains('static')) return;
  e.preventDefault();
  if (!webglOK()) { noRoom('이 브라우저(또는 미리보기 창)에서는 3D 그래픽(WebGL)을 쓸 수 없어서 방을 열 수 없어요. 글은 아래 목록에서 볼 수 있어요.'); return; }
  setHash(''); goRoom();
});
addEventListener('hashchange', () => { if (location.hash === '#list') goStatic(); else goRoom(); });
if (!webglOK() || location.hash === '#list') goStatic(!webglOK() ? 'no webgl2' : '#list');
else goRoom();

async function boot() {
  root.classList.add('loading');
  const bar = $('#load i');
  const meta = await (await fetch(ASSETS + 'scene.json')).json();
  const V = a => new Vector3(...a);
  let raf = 0, running = false, last = performance.now(), ledT = 0, skip = false, minuteT = 0, hitchUntil = 0, texDirty = false;

  /* ───────── 렌더러, 장면 ───────── */
  const canvas = $('#room');
  // 기본 프레임버퍼는 마지막 합성 한 번만 받으므로 안티앨리어싱을 끈다 (MSAA는 장면 렌더 타깃에서만)
  const renderer = new WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NoToneMapping;
  const gl = renderer.getContext();
  const scene = new Scene();
  scene.background = new Color('#05060c');
  const camera = new PerspectiveCamera(meta.camera.vfov, meta.camera.aspect, .02, 200);
  const ANISO = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  /* ───────── 불러오기 (진행률 표시) ───────── */
  const manager = new LoadingManager();
  manager.onProgress = (_, done, total) => { bar.style.width = `${Math.round(done / total * 100)}%`; };
  const tl = new TextureLoader(manager);
  const loadTex = (name, flip = false, srgb = true) => new Promise((res, rej) => tl.load(ASSETS + name, t => { t.flipY = flip; t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace; t.anisotropy = ANISO; res(t); }, undefined, rej));
  const GROUPS = meta.bake_groups || ['shell', 'floor', 'desk'];
  // 휴대폰(터치 위주이거나 화면이 작은 기기)은 4096 라이트맵 대신 절반 크기 판을 받는다 (첫 화면 미리 받기와 같은 규칙)
  const SMALL = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 700;
  const texName = g => (SMALL && (meta.mobile_tex || []).includes(g)) ? `bake_${g}_m.webp` : `bake_${g}.webp`;
  const loader = new GLTFLoader(manager); loader.setMeshoptDecoder(MeshoptDecoder);
  const [gltf, tCity, tDrops, ...tBaked] = await Promise.all([
    loader.loadAsync(ASSETS + 'room.glb'), loadTex('city.webp', true), loadTex('drops.webp', true, false),
    ...GROUPS.map(g => loadTex(texName(g)))
  ]);
  tDrops.wrapS = tDrops.wrapT = RepeatWrapping; tDrops.anisotropy = 1;
  const baked = Object.fromEntries(GROUPS.map((g, i) => ['baked_' + g, tBaked[i]]));
  const outside = [];   // 유리 너머로 비칠 물체 (도시, 창 둘레)
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    const key = Object.keys(baked).find(k => o.name.startsWith(k) || (o.parent && o.parent.name.startsWith(k)));
    o.material = new MeshBasicMaterial({ map: baked[key] || null, color: baked[key] ? 0xffffff : 0x111111 });
    o.matrixAutoUpdate = false; o.updateMatrix();
    if (key === 'baked_shell') outside.push(o);
  });
  gltf.scene.updateMatrixWorld(true);
  scene.add(gltf.scene);

  /* ───────── 네 귀퉁이로 사각형 만들기 ───────── */
  function quad(c, mat, add = true) {
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute([...c[0], ...c[1], ...c[2], ...c[0], ...c[2], ...c[3]], 3));
    g.setAttribute('uv', new Float32BufferAttribute([0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1], 2));
    g.computeBoundingBox(); g.computeBoundingSphere();
    const m = new Mesh(g, mat); m.matrixAutoUpdate = false; if (add) scene.add(m); return m;
  }
  const city = quad(meta.city, new MeshBasicMaterial({ map: tCity }));
  outside.push(city);
  outside.forEach(o => o.layers.enable(1));

  /* ───────── 모니터 화면 (캔버스) ───────── */
  const mc = meta.mon_main_screen.map(V);
  const screenW = mc[0].distanceTo(mc[1]);
  const mainCv = document.createElement('canvas'); mainCv.width = 1600; mainCv.height = 900;
  const mainTex = new CanvasTexture(mainCv); mainTex.colorSpace = SRGBColorSpace; mainTex.anisotropy = ANISO;
  const mainMesh = quad(meta.mon_main_screen, new MeshBasicMaterial({ map: mainTex }));
  const sq = meta.mon_side_screen.map(V), sideWide = sq[0].distanceTo(sq[1]) > sq[0].distanceTo(sq[3]);   // 가로 모니터인지
  const sideCv = document.createElement('canvas'); sideCv.width = sideWide ? 960 : 540; sideCv.height = sideWide ? 540 : 960;
  const sideTex = new CanvasTexture(sideCv); sideTex.colorSpace = SRGBColorSpace; sideTex.anisotropy = ANISO;
  const sideMesh = quad(meta.mon_side_screen, new MeshBasicMaterial({ map: sideTex }));
  // 화면을 아주 살짝 앞으로 (구운 화면과 겹쳐 깜빡이지 않게)
  for (const [m, c] of [[mainMesh, meta.mon_main_screen], [sideMesh, meta.mon_side_screen]]) {
    const n = new Vector3().subVectors(V(c[1]), V(c[0])).cross(new Vector3().subVectors(V(c[3]), V(c[0]))).normalize();
    m.position.addScaledVector(n, .0006); m.updateMatrix();
  }
  // 줌했을 때 화면 위에 얹는 또렷한 캔버스: 화면 네 귀퉁이(왼위, 오른위, 오른아래, 왼아래)와 화면을 가리는 물체(포스트잇)
  const scrWorld = [3, 2, 1, 0].map(i => V(meta.mon_main_screen[i]).applyMatrix4(mainMesh.matrix));
  const occluders = (meta.screen_occluders || []).map(([a, b]) => [0, 1, 2, 3, 4, 5, 6, 7].map(i => new Vector3(i & 1 ? b[0] : a[0], i & 2 ? b[1] : a[1], i & 4 ? b[2] : a[2])));
  const hd = { cv: $('#screen-hd'), on: false, prev: null, w: 0, h: 0, inv: null, d: null };
  if (!hd.cv) { hd.cv = document.createElement('canvas'); hd.cv.id = 'screen-hd'; hd.cv.setAttribute('aria-hidden', 'true'); canvas.after(hd.cv); }

  /* ───────── 빗방울 유리: 바깥만 반 해상도로 그려 둔 그림을 굴절해 비춘다 ───────── */
  const rtOut = new WebGLRenderTarget(4, 4, { type: HalfFloatType, depthBuffer: true });
  const glassMat = new ShaderMaterial({
    uniforms: { tScene: { value: rtOut.texture }, tDrops: { value: tDrops }, res: { value: new Vector2(1, 1) }, time: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform sampler2D tScene; uniform sampler2D tDrops; uniform vec2 res; uniform float time; varying vec2 vUv;
      vec3 S(vec2 u){ return texture2D(tScene, clamp(u, .001, .999)).rgb; }
      void main(){
        vec2 suv = gl_FragCoord.xy / res, px = 2. / res;
        vec2 p = vUv * vec2(1.15, 1.35);
        vec4 a = texture2D(tDrops, p);
        vec4 b = texture2D(tDrops, p * vec2(.72, .62) + vec2(.37, time * .011));
        float wb = smoothstep(.6, .85, b.b) * b.a;
        vec2 n = (a.rg * 2. - 1.) * a.a;
        n = mix(n, b.rg * 2. - 1., wb);
        float h = max(a.b, b.b * wb), wet = max(a.a, wb);
        vec3 base = S(suv) * .36 + (S(suv + px) + S(suv - px) + S(suv + vec2(px.x, -px.y)) + S(suv + vec2(-px.x, px.y))) * .16;
        vec3 drop = S(suv - n * vec2(res.y / res.x, 1.) * .028);
        vec3 c = mix(base, drop, smoothstep(.05, .5, wet));
        float rim = smoothstep(.45, .95, length(n)) * wet;
        c *= 1. + h * .18 - rim * .45;
        float sp = pow(max(dot(n, normalize(vec2(-.5, .6))), 0.), 7.) * wet;
        c += vec3(1., .82, .58) * sp * .32;
        c = mix(c, c * vec3(.93, .97, 1.05), .35);
        gl_FragColor = vec4(c, 1.);
      }`
  });
  const glass = [quad(meta.glass_l, glassMat), quad(meta.glass_r, glassMat)];
  glass.forEach(g => { g.renderOrder = 10; g.layers.disable(1); });
  const glassBox = new Box3(); glass.forEach(g => glassBox.union(g.geometry.boundingBox));

  /* ───────── 스위치 LED: 점 하나짜리 그리기 한 번 ───────── */
  const ledTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.2, 'rgba(255,255,255,.8)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new CanvasTexture(c); })();
  // 랙 장비 LED (파랑 0, 초록 1). 예전 장면 파일(switch_leds)도 읽는다
  const ledGeo = new BufferGeometry(), eyeP = V(meta.camera.pos);
  const LEDS = meta.leds || meta.switch_leds.map((p, i) => [...p, i < 15 ? 1 : 2]);
  ledGeo.setAttribute('position', new Float32BufferAttribute(LEDS.flatMap(p => { const v = V(p.slice(0, 3)); return v.addScaledVector(eyeP.clone().sub(v).normalize(), .004).toArray(); }), 3));
  const ledBase = LEDS.map(p => [[.25, .55, 1], [.35, 1, .5], [1, .75, .29]][p[3]] || [.35, 1, .5]);
  const ledCol = new Float32BufferAttribute(ledBase.flat(), 3); ledGeo.setAttribute('color', ledCol);
  const leds = new Points(ledGeo, new PointsMaterial({ map: ledTex, size: .01, vertexColors: true, blending: AdditiveBlending, depthWrite: false, transparent: true }));
  leds.matrixAutoUpdate = false; scene.add(leds);

  /* ───────── 후처리: 장면 → 밝은 곳 1/4 · 1/8 번짐 → 합성(비네팅, 필름 입자, sRGB) ───────── */
  const isMobile = matchMedia('(pointer: coarse)').matches;
  const rtScene = new WebGLRenderTarget(4, 4, { type: HalfFloatType, samples: 0 });
  const rtA = new WebGLRenderTarget(4, 4, { type: HalfFloatType, depthBuffer: false }), rtB = rtA.clone(), rtC = rtA.clone(), rtD = rtA.clone();
  [rtA, rtB, rtC, rtD].forEach(r => { r.texture.minFilter = r.texture.magFilter = LinearFilter; r.texture.generateMipmaps = false; });
  const fsCam = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const fsQuad = new Mesh(new PlaneGeometry(2, 2));
  const VS = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;
  const brightMat = new ShaderMaterial({
    uniforms: { t: { value: null }, texel: { value: new Vector2() } }, vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D t; uniform vec2 texel; varying vec2 vUv;
      vec3 f(vec2 o){ vec3 c = texture2D(t, vUv + o * texel).rgb; float l = max(c.r, max(c.g, c.b)); float k = clamp((l - .62) / .5, 0., 1.); return c * k * k; }
      void main(){ gl_FragColor = vec4((f(vec2(-1., -1.)) + f(vec2(1., -1.)) + f(vec2(-1., 1.)) + f(vec2(1., 1.))) * .25, 1.); }`
  });
  const blurMat = new ShaderMaterial({
    uniforms: { t: { value: null }, dir: { value: new Vector2() } }, vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D t; uniform vec2 dir; varying vec2 vUv;
      void main(){ vec3 c = texture2D(t, vUv).rgb * .227;
        c += (texture2D(t, vUv + dir * 1.385).rgb + texture2D(t, vUv - dir * 1.385).rgb) * .316;
        c += (texture2D(t, vUv + dir * 3.231).rgb + texture2D(t, vUv - dir * 3.231).rgb) * .07;
        gl_FragColor = vec4(c, 1.); }`
  });
  const downMat = new ShaderMaterial({
    uniforms: { t: { value: null }, texel: { value: new Vector2() } }, vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D t; uniform vec2 texel; varying vec2 vUv;
      void main(){ gl_FragColor = vec4((texture2D(t, vUv + texel * vec2(-.5)).rgb + texture2D(t, vUv + texel * vec2(.5)).rgb + texture2D(t, vUv + texel * vec2(-.5, .5)).rgb + texture2D(t, vUv + texel * vec2(.5, -.5)).rgb) * .25, 1.); }`
  });
  const finalMat = new ShaderMaterial({
    uniforms: { tScene: { value: rtScene.texture }, tB1: { value: rtA.texture }, tB2: { value: rtC.texture }, time: { value: 0 }, aspect: { value: 1 }, fade: { value: 0 } },
    vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D tScene, tB1, tB2; uniform float time, aspect, fade; varying vec2 vUv;
      float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      void main(){
        vec3 c = texture2D(tScene, vUv).rgb + texture2D(tB1, vUv).rgb * .32 + texture2D(tB2, vUv).rgb * .26;
        vec2 q = (vUv - .5) * vec2(aspect, 1.);
        c *= mix(1., smoothstep(1.25, .25, length(q)), .55);
        c = mix(c, vec3(.0016, .0018, .0039), fade);
        gl_FragColor = vec4(c, 1.);
        #include <colorspace_fragment>
        gl_FragColor.rgb += (rnd(vUv * 1000. + fract(time) * 37.) - .5) * .008;
      }`
  });
  function pass(mat, target) { fsQuad.material = mat; renderer.setRenderTarget(target); renderer.render(fsQuad, fsCam); }

  /* ───────── 모니터 속 글 목록 ───────── */
  await Promise.race([Promise.all([document.fonts.load('600 40px "Pretendard Variable"'), document.fonts.load('500 16px "JetBrains Mono"')]), new Promise(r => setTimeout(r, 1800))]);
  const SANS = '"Pretendard Variable", Pretendard, system-ui, sans-serif', MONO = '"JetBrains Mono", ui-monospace, monospace';
  const ui = { cursor: 0, top: 0, hoverBtn: false, layout: 'wide', zoom: false, rows: [], btn: null, list: null };
  const N = posts.length;
  const LAYOUT = {
    // 화면 좌표: 넓은 화면은 1600×900, 좁은 화면(휴대폰)은 글자를 크게 쓰려고 560×315 (휴대폰 화면에서 제목이 14px 안팎)
    wide: { W: 1600, H: 900 },
    compact: { W: 560, H: 315 }
  };
  const fmtDate = d => d.replace(/\./g, '. ') + '.';
  function roundRect(x, a, b, w, h, r) { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); }
  function clip(x, s, w) { if (x.measureText(s).width <= w) return s; while (s.length && x.measureText(s + '…').width > w) s = s.slice(0, -1); return s + '…'; }
  function wrap(x, s, w) {
    const out = []; let line = '';
    for (const word of s.split(' ')) {
      const t = line ? line + ' ' + word : word;
      if (x.measureText(t).width > w && line) { out.push(line); line = word; } else line = t;
      while (x.measureText(line).width > w && line.length > 1) { let k = line.length; while (k > 1 && x.measureText(line.slice(0, k)).width > w) k--; out.push(line.slice(0, k)); line = line.slice(k); }
    }
    if (line) out.push(line); return out;
  }
  function clock() { const d = new Date(); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; }
  function visibleRows() { return ui.layout === 'wide' ? 12 : 6; }
  function keepInView() { const v = visibleRows(); if (ui.cursor < ui.top) ui.top = ui.cursor; if (ui.cursor >= ui.top + v) ui.top = ui.cursor - v + 1; ui.top = clamp(ui.top, 0, Math.max(0, N - v)); }

  // 줌해서 또렷한 캔버스가 떠 있으면 그쪽만 그리고, 3D 텍스처(큰 업로드)는 줌에서 나올 때 한 번만 다시 그린다
  function drawMain() {
    if (hd.on) { paintHD(hd.d); texDirty = true; }
    else paintTex();
  }
  function paintTex() { paint(mainCv); mainTex.needsUpdate = true; texDirty = false; hitchUntil = performance.now() + 300; }
  // mt: 화면 좌표(W×H) → 캔버스 픽셀 아핀 변환. 없으면 캔버스 전체에 맞춘다
  function paint(cv, mt) {
    const L = LAYOUT[ui.layout], { W, H } = L, x = cv.getContext('2d');
    x.globalCompositeOperation = 'source-over';
    if (mt) { x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, cv.width, cv.height); x.setTransform(...mt); }
    else x.setTransform(cv.width / W, 0, 0, cv.height / H, 0, 0);
    // 작은 좌표계를 크게 늘려 그리므로 글자 간격을 작은 크기 기준 정수 픽셀로 맞추지 않게 한다 (Chrome)
    if ('textRendering' in x) x.textRendering = 'geometricPrecision';
    const k = W / 1600;   // 좁은 화면은 같은 구성을 반으로 줄인 좌표계에서 글자만 키운다
    const g = x.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#141826'); g.addColorStop(1, '#22233a'); x.fillStyle = g; x.fillRect(0, 0, W, H);
    // 상단 바
    const tb = ui.layout === 'wide' ? 30 : 16;
    x.fillStyle = '#0d0e12'; x.fillRect(0, 0, W, tb);
    x.font = `600 ${ui.layout === 'wide' ? 14 : 9}px ${MONO}`; x.textBaseline = 'middle';
    ['1', '2', '3'].forEach((s, i) => { const r = ui.layout === 'wide' ? 1 : .6, cx = 22 * r + i * 30 * r; if (i === 0) { x.fillStyle = '#7aa2ff'; roundRect(x, cx - 9 * r, tb / 2 - 8 * r, 18 * r, 16 * r, 8 * r); x.fill(); } x.fillStyle = i === 0 ? '#0d1020' : '#7d8597'; x.textAlign = 'center'; x.fillText(s, cx, tb / 2 + 1); });
    x.textAlign = 'right'; x.fillStyle = '#a6adbd'; x.fillText(clock(), W - 16, tb / 2 + 1);
    x.textAlign = 'left';
    // 브라우저 창
    const m = ui.layout === 'wide' ? 34 : 8;
    const bx = m, by = tb + (ui.layout === 'wide' ? 20 : 6), bw = W - m * 2, bh = H - by - (ui.layout === 'wide' ? 24 : 8);
    x.fillStyle = '#121316'; roundRect(x, bx, by, bw, bh, 10 * Math.max(k, .7)); x.fill();
    x.strokeStyle = '#7aa2ff'; x.lineWidth = ui.layout === 'wide' ? 2 : 1.5; roundRect(x, bx, by, bw, bh, 10 * Math.max(k, .7)); x.stroke();
    const ah = ui.layout === 'wide' ? 44 : 22;
    x.fillStyle = '#1a1b1f'; x.fillRect(bx + 1, by + 1, bw - 2, ah);
    x.fillStyle = '#26282d'; roundRect(x, bx + (ui.layout === 'wide' ? 90 : 14), by + ah * .22, bw - (ui.layout === 'wide' ? 180 : 28), ah * .56, ah * .28); x.fill();
    x.fillStyle = '#9a9ca2'; x.font = `500 ${ui.layout === 'wide' ? 14 : 9}px ${SANS}`;
    x.fillText(`egowa.github.io/posts/${ui.zoom && N ? posts[ui.cursor].s + '/' : ''}`, bx + (ui.layout === 'wide' ? 108 : 26), by + ah / 2 + 1);
    const cy0 = by + ah;
    ui.rows = []; ui.btn = null;
    if (ui.layout === 'wide') drawWide(x, bx, cy0, bw, by + bh - cy0); else drawCompact(x, bx, cy0, bw, by + bh - cy0);
    x.textBaseline = 'alphabetic';
  }
  function drawWide(x, bx, y0, bw, h) {
    const lx = bx + 56, lw = 780, rowH = 50, v = visibleRows();
    x.fillStyle = '#ececee'; x.font = `700 28px ${SANS}`; x.fillText('글', lx, y0 + 52);
    x.fillStyle = '#7d8088'; x.font = `500 17px ${SANS}`; x.fillText(`${N}편 · 최신 글이 위`, lx + 40, y0 + 53);
    const ry = y0 + 92;
    for (let r = 0; r < v && ui.top + r < N; r++) {
      const i = ui.top + r, p = posts[i], y = ry + r * rowH, on = i === ui.cursor;
      if (on) {
        x.fillStyle = ui.zoom ? 'rgba(122,162,255,.16)' : 'rgba(255,255,255,.05)'; roundRect(x, lx - 16, y, lw + 32, rowH - 6, 8); x.fill();
        if (ui.zoom) { x.fillStyle = '#7aa2ff'; roundRect(x, lx - 16, y + 9, 4, rowH - 24, 2); x.fill(); }
      }
      const my = y + (rowH - 6) / 2;
      x.fillStyle = on ? '#9fb8ff' : '#62656c'; x.font = `500 15px ${MONO}`; x.textAlign = 'right'; x.fillText(String(N - i).padStart(2, '0'), lx + 22, my + 1);
      x.textAlign = 'left'; x.fillStyle = on ? '#ffffff' : '#cfd0d4'; x.font = `${on ? 600 : 500} 20px ${SANS}`; x.fillText(clip(x, p.t, lw - 190), lx + 44, my + 1);
      x.fillStyle = '#6f7178'; x.font = `400 15px ${SANS}`; x.textAlign = 'right'; x.fillText(fmtDate(p.d), lx + lw, my + 1); x.textAlign = 'left';
      ui.rows.push({ i, x0: lx - 16, y0: y, x1: lx + lw + 16, y1: y + rowH - 6 });
    }
    // 스크롤 막대
    if (N > v) {
      const sh = v * rowH - 6, th = Math.max(40, sh * v / N), ty = ry + (sh - th) * (ui.top / (N - v));
      x.fillStyle = 'rgba(255,255,255,.06)'; roundRect(x, lx + lw + 30, ry, 4, sh, 2); x.fill();
      x.fillStyle = 'rgba(255,255,255,.28)'; roundRect(x, lx + lw + 30, ty, 4, th, 2); x.fill();
    }
    // 오른쪽: 고른 글 미리보기
    const px = bx + 56 + lw + 84, pw = bx + bw - 56 - px, p = posts[ui.cursor];
    x.fillStyle = '#26282e'; x.fillRect(px - 42, y0 + 30, 1, h - 90);
    if (p) {
      let y = y0 + 60;
      x.fillStyle = '#7aa2ff'; x.font = `600 16px ${SANS}`; x.fillText(`No.${N - ui.cursor}  ·  ${fmtDate(p.d)}  ·  ${p.m}분`, px, y);
      y += 52; x.fillStyle = '#f4f4f5'; x.font = `700 34px ${SANS}`;
      const tl = wrap(x, p.t, pw).slice(0, 3); tl.forEach((l, i) => x.fillText(l, px, y + i * 44)); y += (tl.length - 1) * 44 + 30;
      x.font = `500 15px ${SANS}`; let tx = px;
      (p.g || []).slice(0, 4).forEach(t => { const tw = x.measureText(t).width + 24; if (tx + tw > px + pw) return; x.fillStyle = '#23252b'; roundRect(x, tx, y, tw, 30, 15); x.fill(); x.fillStyle = '#b9bbc1'; x.fillText(t, tx + 12, y + 20); tx += tw + 8; });
      y += 30 + 40;
      x.fillStyle = '#b4b6bc'; x.font = `400 18px ${SANS}`;
      const by = y0 + h - 150, max = Math.max(1, Math.floor((by - 24 - y) / 30)), body = wrap(x, p.x || '', pw);
      body.slice(0, max).forEach((l, i) => x.fillText(i === max - 1 && body.length > max ? clip(x, l + '…', pw) : l, px, y + i * 30));
      const bw2 = 168, bh2 = 50;
      x.fillStyle = ui.hoverBtn ? '#9bb8ff' : '#7aa2ff'; roundRect(x, px, by, bw2, bh2, 25); x.fill();
      x.fillStyle = '#0d1020'; x.font = `700 19px ${SANS}`; x.fillText('글 읽기', px + 30, by + 32); x.font = `600 17px ${MONO}`; x.fillText('↵', px + 120, by + 32);
      ui.btn = { x0: px, y0: by, x1: px + bw2, y1: by + bh2 };
    }
    // 아래 도움말
    const fy = y0 + h - 30;
    x.fillStyle = '#1a1b1f'; x.fillRect(bx + 1, fy - 22, bw - 2, 51);
    x.font = `500 14px ${MONO}`; x.fillStyle = '#80848f'; x.textBaseline = 'middle';
    const hints = ui.zoom ? [['↑↓', '고르기'], ['↵', '읽기'], ['esc', '방으로']] : [['click', '모니터를 눌러 글 고르기']];
    let hx = bx + 170;   // 왼쪽 아래 귀퉁이는 모니터 베젤에 붙은 포스트잇이 가린다
    hints.forEach(([kk, t]) => { const kw = x.measureText(kk).width + 16; x.fillStyle = '#2a2c32'; roundRect(x, hx, fy - 12, kw, 24, 5); x.fill(); x.fillStyle = '#c9ccd4'; x.fillText(kk, hx + 8, fy + 1); x.fillStyle = '#80848f'; x.font = `500 15px ${SANS}`; x.fillText(t, hx + kw + 8, fy + 1); hx += kw + 8 + x.measureText(t).width + 28; x.font = `500 14px ${MONO}`; });
    x.textAlign = 'right'; x.fillStyle = '#62656c'; x.font = `500 14px ${MONO}`; x.fillText(`${ui.cursor + 1} / ${N}`, bx + bw - 40, fy + 1); x.textAlign = 'left';
  }
  function drawCompact(x, bx, y0, bw, h) {
    // 휴대폰: 미리보기 없이 큰 글자 목록만. 고른 글은 화면 아래 버튼 줄에 제목과 함께 나온다.
    const lx = bx + 14, lw = bw - 28, rowH = 39, v = visibleRows();
    const ry = y0 + 8;
    for (let r = 0; r < v && ui.top + r < N; r++) {
      const i = ui.top + r, p = posts[i], y = ry + r * rowH, on = i === ui.cursor;
      if (on) { x.fillStyle = ui.zoom ? 'rgba(122,162,255,.2)' : 'rgba(255,255,255,.05)'; roundRect(x, lx - 6, y, lw + 12, rowH - 3, 6); x.fill(); }
      const my = y + (rowH - 3) / 2;
      x.fillStyle = on ? '#9fb8ff' : '#666a72'; x.font = `500 11px ${MONO}`; x.textAlign = 'right'; x.fillText(String(N - i).padStart(2, '0'), lx + 14, my + 1);
      x.textAlign = 'left'; x.fillStyle = on ? '#fff' : '#d8d9dd'; x.font = `${on ? 600 : 500} 20px ${SANS}`; x.fillText(clip(x, p.t, lw - 32), lx + 24, my + 1);
      ui.rows.push({ i, x0: lx - 6, y0: y, x1: lx + lw + 6, y1: y + rowH - 3 });
    }
    if (N > v) { const sh = v * rowH - 3, th = Math.max(20, sh * v / N), ty = ry + (sh - th) * (ui.top / (N - v)); x.fillStyle = 'rgba(255,255,255,.3)'; roundRect(x, bx + bw - 6, ty, 3, th, 1.5); x.fill(); }
  }
  // 세로 모니터: 애드가드 로그가 천천히 흐른다
  const term = ['egowa@arch ~ $ journalctl -fu adguardhome'];
  const domains = ['github.com', 'nixos.org', 'tailscale.com', 'jellyfin.home', 'cache.nixos.org', 'archlinux.org', 'hub.docker.com', 'gohugo.io'];
  for (let i = 0; i < 26; i++) term.push(`02:${String(10 + (i >> 2)).padStart(2, '0')}:${String((i * 7) % 60).padStart(2, '0')} query ${domains[i % 6]} A`);
  function drawSide() {
    // 세로 모니터면 720×1280, 가로 모니터면 1280×720 좌표계에 터미널 한 장
    const W = sideWide ? 1280 : 720, H = sideWide ? 720 : 1280;
    const x = sideCv.getContext('2d'), s = sideCv.width / W;
    x.setTransform(s, 0, 0, s, 0, 0);
    x.fillStyle = '#0e0f13'; x.fillRect(0, 0, W, H);
    x.strokeStyle = '#7aa2ff'; x.lineWidth = 2; roundRect(x, 12, 40, W - 24, H - 60, 10); x.stroke();
    x.fillStyle = '#16171c'; x.fillRect(0, 0, W, 30); x.fillStyle = '#7d8597'; x.font = `500 15px ${MONO}`; x.fillText('journalctl -fu adguardhome', 18, 20);
    x.font = `500 19px ${MONO}`; x.textBaseline = 'alphabetic';
    const lh = 29, max = Math.floor((H - 100) / lh), cols = Math.floor((W - 60) / 11.5);
    term.slice(-max).forEach((l, i) => { x.fillStyle = l.startsWith('egowa@') ? '#7aa2ff' : l.startsWith('#') ? '#e9e9ea' : l.includes('BLOCK') ? '#ff8f8f' : '#9aa1ae'; x.fillText(l.slice(0, cols), 30, 80 + i * lh); });
    sideTex.needsUpdate = true;
  }
  let termTimer = 0;
  function tickTerm(dt, visible) {
    termTimer -= dt; if (termTimer > 0) return; termTimer = .8 + Math.random() * 1.6;
    const t = new Date(); const ts = `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}:${String(t.getSeconds()).padStart(2, '0')}`;
    term.push(Math.random() < .08 ? `${ts} BLOCK ads.example.net` : `${ts} query ${domains[Math.random() * domains.length | 0]} A`);
    if (term.length > 80) term.splice(1, term.length - 60);
    if (visible) drawSide(); else sideDirty = true;
  }
  let sideDirty = false;

  /* ───────── 카메라: 의자 자리에서 고개를 좌우로 (약 ±120°) 돌려 본다 ───────── */
  const eye = V(meta.camera.pos);
  const fwd0 = V(meta.camera.target).sub(eye).normalize();
  const YAW0 = Math.atan2(fwd0.x, -fwd0.z), PITCH0 = Math.asin(fwd0.y);
  const YAW_MAX = MathUtils.degToRad(120), PITCH_MIN = MathUtils.degToRad(-38), PITCH_MAX = MathUtils.degToRad(32);
  const dirOf = (yaw, pitch, out = new Vector3()) => out.set(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), -Math.cos(yaw) * Math.cos(pitch));
  // look: 사용자가 돌린 시선(기준 방향에서 얼마나), cur: 지금 카메라, goal: 가려는 곳
  const look = { yaw: 0, pitch: 0, vyaw: 0, vpitch: 0 };
  const cur = { pos: eye.clone(), yaw: YAW0, pitch: PITCH0, fov: meta.camera.vfov }, goal = { pos: eye.clone(), yaw: YAW0, pitch: PITCH0, fov: meta.camera.vfov };
  const mCenter = mc[0].clone().add(mc[2]).multiplyScalar(.5);
  const mNormal = new Vector3().subVectors(mc[1], mc[0]).cross(new Vector3().subVectors(mc[3], mc[0])).normalize();
  const mHeight = mc[0].distanceTo(mc[3]);
  const monitorView = { pos: new Vector3(), yaw: 0, pitch: 0, fov: 40 };
  let homeFov = meta.camera.vfov, portrait = false;
  function fitMonitor() {
    // 화면 폭(또는 높이)이 뷰포트를 거의 채우도록 거리를 잡는다. 아래쪽 버튼 줄 자리는 비워 둔다.
    const fov = 40, vf = MathUtils.degToRad(fov), hf = 2 * Math.atan(Math.tan(vf / 2) * camera.aspect);
    const fill = portrait ? .98 : .9, uiPad = innerHeight > 0 ? (innerHeight - 88) / innerHeight : 1;
    const dW = screenW / 2 / fill / Math.tan(hf / 2), dH = mHeight / 2 / (.94 * uiPad) / Math.tan(vf / 2);
    const d = Math.max(dW, dH, .3);
    monitorView.pos.copy(mCenter).addScaledVector(mNormal, d);
    // 휴대폰 세로 화면: 화면을 위쪽으로 올려 아래 버튼 줄과 겹치지 않게
    const shift = portrait ? -Math.tan(vf / 2) * d * .12 : -Math.tan(vf / 2) * d * .03;
    monitorView.pos.y += shift;
    const dir = mCenter.clone().sub(monitorView.pos).normalize();
    monitorView.yaw = Math.atan2(dir.x, -dir.z); monitorView.pitch = Math.asin(dir.y); monitorView.fov = fov;
    // 줌했을 때 화면 위 글자 크기를 보고 넓은/좁은 구성을 고른다
    const onScreenW = screenW / (2 * d * Math.tan(hf / 2)) * innerWidth;
    const layout = onScreenW >= 820 ? 'wide' : 'compact';
    if (layout !== ui.layout) { ui.layout = layout; keepInView(); drawMain(); }
    if (ui.zoom) setGoalMonitor();
  }
  function setGoalHome() { goal.pos.copy(eye); goal.yaw = YAW0 + look.yaw; goal.pitch = PITCH0 + look.pitch; goal.fov = homeFov; }
  function setGoalMonitor() { goal.pos.copy(monitorView.pos); goal.yaw = monitorView.yaw; goal.pitch = monitorView.pitch; goal.fov = monitorView.fov; }

  /* ───────── 해상도: 프레임 시간을 보고 스스로 조절 ───────── */
  // 기기 화면 그대로(최대 2배)에서 시작한다. 정말 느릴 때만 내리되 CSS 1픽셀(1배) 아래로는 내리지 않는다 — 흐릿해지면 쓸 수가 없다.
  const DPR = Math.min(devicePixelRatio || 1, 2), FLOOR = Math.min(1, DPR);
  let LEVELS = [1, 1.25, 1.5, 1.75, 2].filter(l => l >= FLOOR - .01 && l <= DPR + .01);
  if (!LEVELS.length || LEVELS[LEVELS.length - 1] < DPR - .01) LEVELS.push(DPR);
  const TOP = LEVELS.length - 1;
  let level = TOP, ceiling = TOP;
  let pr = LEVELS[level];
  // ?pr=1 처럼 주면 해상도를 고정한다 (성능 비교용)
  const fixedPr = +new URLSearchParams(location.search).get('pr') || 0;
  if (fixedPr) pr = fixedPr;
  function applySize() {
    const w = innerWidth, h = innerHeight;
    renderer.setPixelRatio(pr); renderer.setSize(w, h, false);
    const W = Math.max(1, Math.round(w * pr)), H = Math.max(1, Math.round(h * pr));
    rtScene.setSize(W, H);
    rtOut.setSize(Math.max(1, W >> 1), Math.max(1, H >> 1));   // 유리에 비칠 바깥은 반 해상도 (유리 셰이더가 어차피 번지게 한다)
    const qw = Math.max(1, W >> 2), qh = Math.max(1, H >> 2), ew = Math.max(1, W >> 3), eh = Math.max(1, H >> 3);
    rtA.setSize(qw, qh); rtB.setSize(qw, qh); rtC.setSize(ew, eh); rtD.setSize(ew, eh);
    glassMat.uniforms.res.value.set(W, H);
    finalMat.uniforms.aspect.value = w / h;
    // 모니터 텍스처 해상도는 창 크기와 기기 배율로만 정한다 (3D 해상도가 바뀔 때마다 바꾸지 않는다).
    // 크기가 바뀌면 GPU 쪽 텍스처를 새로 만들어야 한다 — 안 그러면 예전 크기 그림이 겹쳐 남는다.
    const want = clamp(Math.round(innerWidth * DPR * .9 / 256) * 256, 1280, 2560);
    if (want !== mainCv.width) { mainCv.width = want; mainCv.height = Math.round(want * 9 / 16); mainTex.dispose(); paintTex(); }
    hitchUntil = performance.now() + 500;
  }
  function resize() {
    camera.aspect = innerWidth / innerHeight; portrait = camera.aspect < 1.15;
    const hf = 2 * Math.atan(Math.tan(MathUtils.degToRad(meta.camera.vfov) / 2) * meta.camera.aspect);
    homeFov = portrait ? 66 : Math.max(meta.camera.vfov, MathUtils.radToDeg(2 * Math.atan(Math.tan(hf / 2) / camera.aspect)) * .96);
    fitMonitor();
    if (!ui.zoom) setGoalHome();
    // 세로 화면에서 처음 열면 창 대신 책상과 모니터 쪽을 보게
    if (portrait && !aimed) { aimed = true; const d = mCenter.clone().sub(eye).normalize(); look.yaw = Math.atan2(d.x, -d.z) - YAW0; look.pitch = Math.asin(d.y) - PITCH0; if (!ui.zoom) setGoalHome(); }
    applySize(); wake();
  }
  let aimed = false;
  addEventListener('resize', resize);
  // 프레임 시간 기록: 수직동기 간격(가장 짧은 간격)보다 많이 길면 해상도를 한 단계 내리고, 오래 여유 있으면 한 단계 올린다
  const perf = { samples: [], vsync: 1000 / 60, lastChange: 0, ceilT: 0 };
  function adapt(now, dtMs) {
    if (dtMs > 1000 || fixedPr) return;   // 탭 전환 등
    // 텍스처 업로드·창 크기 변경 직후의 한두 프레임은 세지 않는다 (그걸로 해상도를 내리면 안 된다)
    if (now < hitchUntil) { perf.samples.length = 0; perf.acc = 0; return; }
    if (ceiling < TOP && now > perf.ceilT) ceiling = TOP;   // 내려간 상한은 20초 뒤 풀어 다시 올라갈 기회를 준다
    // 가장 짧은 프레임 간격 = 화면 주사율로 본다. 아주 느린 기기에서 이 값이 느린 프레임으로 굳지 않게 50Hz(20ms) 위로는 잡지 않는다
    perf.vsync = Math.min(20, perf.vsync * 1.0005, Math.max(dtMs, 4));
    perf.samples.push(dtMs); perf.acc = (perf.acc || 0) + dtMs;
    if (perf.samples.length < 30 && !(perf.acc > 750 && perf.samples.length >= 6)) return;
    perf.acc = 0;
    const s = perf.samples.slice().sort((a, b) => a - b), med = s[s.length >> 1]; perf.samples.length = 0;
    if (now - perf.lastChange < 600) return;
    // 목표는 60fps. 120Hz 화면이라고 8ms를 기준으로 삼으면 멀쩡한 기기도 해상도를 깎는다
    const T = Math.max(1000 / 60, perf.vsync);
    if (med > T * 1.45 && level > 0) { ceiling = Math.min(ceiling, level - 1); perf.ceilT = now + 20000; level--; }
    else if (med < T * 1.12 && level < ceiling && now - perf.lastChange > 4000) level++;
    else return;
    perf.lastChange = now; pr = LEVELS[level]; applySize();
  }

  /* ───────── 줌한 화면 위의 또렷한 캔버스 ───────── */
  // 3D 화면 네 귀퉁이를 화면 좌표로 투영하고, 2D 캔버스를 matrix3d(사영 변환)로 정확히 그 자리에 얹는다.
  // 캔버스 크기는 투영된 크기 × 기기 배율이라 글자가 기기 픽셀 그대로 찍힌다. 마우스는 그대로 3D 캔버스가 받는다.
  const pv = new Vector3();
  const toPx = p => { pv.copy(p).project(camera); return [(pv.x + 1) / 2 * innerWidth, (1 - pv.y) / 2 * innerHeight]; };
  function homog(src, dst) {   // src 네 점 → dst 네 점 사영 변환 h0..h7
    const A = [], b = [];
    for (let i = 0; i < 4; i++) {
      const [x, y] = src[i], [u, v] = dst[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    for (let c = 0; c < 8; c++) {
      let p = c; for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]]; [b[c], b[p]] = [b[p], b[c]];
      for (let r = 0; r < 8; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; }
    }
    return b.map((v, i) => v / A[i][i]);
  }
  // 겹친 캔버스는 화면 축에 맞춘 상자(기기 픽셀 단위로 맞춤)이고, 글 목록은 그 안에 아핀 변환으로 직접 그린다.
  // CSS로 늘리거나 기울이지 않으므로 글자가 기기 픽셀에 그대로 찍힌다. (모니터의 아주 작은 원근은 네 귀퉁이 최소제곱으로 흡수, 1px 안팎)
  function paintHD(d) {
    const R = Math.min(devicePixelRatio || 1, 3), Lw = LAYOUT[ui.layout];
    const xs = d.map(p => p[0]), ys = d.map(p => p[1]);
    const L = Math.floor(Math.min(...xs) * R - 2) / R, T = Math.floor(Math.min(...ys) * R - 2) / R;
    const bw = Math.min(4096, Math.ceil((Math.max(...xs) - L) * R + 2)), bh = Math.min(4096, Math.ceil((Math.max(...ys) - T) * R + 2));
    if (hd.cv.width !== bw || hd.cv.height !== bh) { hd.cv.width = bw; hd.cv.height = bh; hd.cv.style.width = bw / R + 'px'; hd.cv.style.height = bh / R + 'px'; }
    const u = d.map(p => (p[0] - L) * R), v = d.map(p => (p[1] - T) * R), W = Lw.W, H = Lw.H;   // d: 왼위, 오른위, 오른아래, 왼아래
    const a = (u[1] - u[0] + u[2] - u[3]) / (2 * W), c = (u[3] - u[0] + u[2] - u[1]) / (2 * H), e = (u[0] + u[1] + u[2] + u[3]) / 4 - a * W / 2 - c * H / 2;
    const b = (v[1] - v[0] + v[2] - v[3]) / (2 * W), dd = (v[3] - v[0] + v[2] - v[1]) / (2 * H), f = (v[0] + v[1] + v[2] + v[3]) / 4 - b * W / 2 - dd * H / 2;
    paint(hd.cv, [a, b, c, dd, e, f]);
    const x = hd.cv.getContext('2d'), toB = ([px, py]) => [(px - L) * R, (py - T) * R];
    x.setTransform(1, 0, 0, 1, 0, 0);
    // 3D 합성과 같은 비네팅 (선형 공간에서 곱하던 값을 sRGB로 옮겨 곱한다)
    const [cx, cy] = toB([innerWidth / 2, innerHeight / 2]), r = innerHeight * 1.25 * R;
    const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
    for (let i = 0; i <= 10; i++) {
      const t = 1 - i / 10, ss = t * t * (3 - 2 * t), k = Math.round(255 * Math.pow(1 - .55 * (1 - ss), 1 / 2.2));
      g.addColorStop(i / 10, `rgb(${k},${k},${k})`);
    }
    x.globalCompositeOperation = 'multiply'; x.fillStyle = g; x.fillRect(0, 0, bw, bh);
    // 화면을 가리는 물체(포스트잇) 자리는 비워 3D 장면이 보이게
    x.globalCompositeOperation = 'destination-in';
    x.beginPath(); d.map(toB).forEach(([p, q], i) => i ? x.lineTo(p, q) : x.moveTo(p, q)); x.closePath(); x.fillStyle = '#000'; x.fill();
    x.globalCompositeOperation = 'destination-out';
    for (const box of occluders) {
      const pts = hull(box.map(p => toB(toPx(p))));
      x.beginPath(); pts.forEach(([p, q], i) => i ? x.lineTo(p, q) : x.moveTo(p, q)); x.closePath(); x.fill(); x.lineWidth = 2; x.stroke();
    }
    x.globalCompositeOperation = 'source-over';
    hd.L = L; hd.T = T; hd.pd = d; hd.d = d;
    hd.cv.style.transform = `translate(${L}px, ${T}px)`;
  }
  function hull(P) {   // 볼록 껍질 (monotone chain)
    P = P.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), lo = [], up = [];
    for (const p of P) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
    for (const p of P.reverse()) { while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
    return lo.slice(0, -1).concat(up.slice(0, -1));
  }
  const gap = (a, b) => Math.max(...a.map((p, i) => Math.hypot(p[0] - b[i][0], p[1] - b[i][1])));
  function updateHD() {
    if (!ui.zoom || leaving) { if (hd.on) hideHD(); return; }
    const d = scrWorld.map(toPx), moved = hd.prev ? gap(d, hd.prev) : 1e9;
    hd.prev = d; hd.d = d;
    if (!hd.on) {
      // 줌이 거의 끝나면(목표까지 2cm 안쪽) 띄운다
      if (cur.pos.distanceToSquared(goal.pos) > 4e-4 || Math.abs(cur.fov - goal.fov) > 1) return;
      hd.on = true; paintHD(d); texDirty = true;
      hd.cv.style.transition = 'opacity .14s'; hd.cv.style.opacity = '1';
      return;
    }
    const R = Math.min(devicePixelRatio || 1, 3), off = gap(d, hd.pd) * R;
    if (off < .2) return;
    // 아직 움직이는 중이면 그려 둔 그림을 사영 변환으로 따라 붙이고, 멈추면 그 자리에서 다시 또렷하게 그린다
    if (moved * R < .05 || off > 40) { paintHD(d); return; }
    const src = hd.pd.map(([x, y]) => [x - hd.L, y - hd.T]), H = homog(src, d);
    hd.cv.style.transform = `matrix3d(${H[0]},${H[3]},0,${H[6]},${H[1]},${H[4]},0,${H[7]},0,0,1,0,${H[2]},${H[5]},0,1)`;
  }
  function hideHD() {
    hd.on = false; hd.prev = null;
    if (texDirty) paintTex();
    hd.cv.style.transition = 'none'; hd.cv.style.opacity = '0';
  }

  /* ───────── 눌러서 가는 물건들 ───────── */
  const hot = [
    { id: 'monitor', box: new Box3().setFromObject(mainMesh).expandByScalar(.02), tip: ['모니터', '글 목록 보기'], go: () => zoomIn() },
    { id: 'bookcase', box: new Box3(V(meta.hotspots.bookcase[0]), V(meta.hotspots.bookcase[1])), tip: ['책장', '주제별로 보기'], go: () => leave(LINKS.tags) },
    { id: 'about', box: new Box3(...(meta.hotspots.about || meta.hotspots.cork).map(V)).expandByScalar(.03), tip: meta.hotspots.about ? ['액자', '소개'] : ['코르크 보드', '소개'], go: () => leave(LINKS.about) }
  ].filter(h => h.id === 'monitor' || h.go);

  /* ───────── 상호작용 ───────── */
  const ray = new Raycaster(), ndc = new Vector2(9, 9), hit = new Vector3();
  let needPick = false, hover = null, drag = null, lastInput = performance.now(), touchy = isMobile;
  const tip = $('#tip');
  const setNdc = e => ndc.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
  function pick() {
    ray.setFromCamera(ndc, camera);
    if (ui.zoom) {
      const h = ray.intersectObject(mainMesh, false)[0];
      if (!h) return { kind: 'none' };
      const L = LAYOUT[ui.layout], px = h.uv.x * L.W, py = (1 - h.uv.y) * L.H;
      if (ui.btn && px >= ui.btn.x0 && px <= ui.btn.x1 && py >= ui.btn.y0 && py <= ui.btn.y1) return { kind: 'btn' };
      const row = ui.rows.find(r => px >= r.x0 && px <= r.x1 && py >= r.y0 && py <= r.y1);
      return row ? { kind: 'row', i: row.i } : { kind: 'screen' };
    }
    let best = null, bd = Infinity;
    for (const h of hot) { const p = ray.ray.intersectBox(h.box, hit); if (p) { const d = p.distanceTo(ray.ray.origin); if (d < bd) { bd = d; best = h; } } }
    return best ? { kind: 'hot', h: best } : { kind: 'none' };
  }
  function setHover(r, e) {
    const key = r.kind === 'hot' ? r.h.id : r.kind === 'row' ? 'row' + r.i : r.kind;
    canvas.style.cursor = r.kind === 'hot' || r.kind === 'row' || r.kind === 'btn' ? 'pointer' : drag ? 'grabbing' : ui.zoom ? '' : 'grab';
    if (r.kind === 'row' && r.i !== ui.cursor) setCursor(r.i);
    const hb = r.kind === 'btn'; if (hb !== ui.hoverBtn) { ui.hoverBtn = hb; drawMain(); }
    if (key === hover) return; hover = key;
    tip.hidden = !(r.kind === 'hot' && !touchy);
    if (r.kind === 'hot') { tip.querySelector('b').textContent = r.h.tip[0]; tip.querySelector('span').textContent = r.h.tip[1]; }
  }
  canvas.addEventListener('pointerdown', e => {
    touchy = e.pointerType !== 'mouse'; lastInput = performance.now(); wake();
    drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, t: performance.now(), moved: false, id: e.pointerId };
    look.vyaw = look.vpitch = 0;
  });
  addEventListener('pointermove', e => {
    lastInput = performance.now(); wake();
    if (e.target === canvas) { setNdc(e); needPick = true; tip.style.transform = `translate(${e.clientX + 16}px, ${e.clientY + 18}px)`; }
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY;
    if (!drag.moved && Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 6) { drag.moved = true; canvas.setPointerCapture?.(e.pointerId); canvas.style.cursor = 'grabbing'; tip.hidden = true; }
    if (!drag.moved || ui.zoom) return;
    // 끌면 방을 잡아 돌리는 느낌: 오른쪽으로 끌면 시선은 왼쪽으로
    const k = MathUtils.degToRad(camera.fov) / innerHeight * 1.05;
    look.yaw = clamp(look.yaw - dx * k, -YAW_MAX, YAW_MAX); look.pitch = clamp(look.pitch + dy * k, PITCH_MIN - PITCH0, PITCH_MAX - PITCH0);
    const dt = Math.max(8, performance.now() - drag.t) / 1000; drag.t = performance.now();
    look.vyaw = -dx * k / dt; look.vpitch = dy * k / dt;
    setGoalHome();
  });
  addEventListener('pointerup', e => {
    if (!drag || drag.id !== e.pointerId) return;
    const d = drag; drag = null; canvas.style.cursor = '';
    if (d.moved) { if (performance.now() - d.t > 80) look.vyaw = look.vpitch = 0; return; }
    look.vyaw = look.vpitch = 0;
    if (e.target !== canvas) return;
    setNdc(e); const r = pick();
    if (ui.zoom) {
      if (r.kind === 'row') { if (touchy && ui.armed !== r.i) { ui.armed = r.i; setCursor(r.i); } else openPost(); }   // 터치는 한 번 눌러 고르고, 한 번 더 눌러 연다
      else if (r.kind === 'btn') openPost();
      else if (r.kind === 'none') zoomOut();
    } else if (r.kind === 'hot') r.h.go();
  });
  canvas.addEventListener('pointerleave', () => { if (!drag) { ndc.set(9, 9); setHover({ kind: 'none' }); } });
  canvas.addEventListener('wheel', e => {
    e.preventDefault(); lastInput = performance.now(); wake();
    if (ui.zoom) { wheelAcc += e.deltaY; const step = e.deltaMode === 1 ? 1 : 50; while (Math.abs(wheelAcc) >= step) { const s = Math.sign(wheelAcc); wheelAcc -= s * step; ui.top = clamp(ui.top + s, 0, Math.max(0, N - visibleRows())); ui.cursor = clamp(ui.cursor, ui.top, ui.top + visibleRows() - 1); } drawMain(); syncBar(); return; }
    const k = MathUtils.degToRad(camera.fov) / innerHeight * .8;
    look.yaw = clamp(look.yaw + (e.shiftKey ? e.deltaY : e.deltaX || e.deltaY) * k, -YAW_MAX, YAW_MAX); setGoalHome();
  }, { passive: false });
  let wheelAcc = 0;

  addEventListener('keydown', e => {
    if (root.classList.contains('static') || e.altKey || e.ctrlKey || e.metaKey) return;
    const inField = document.activeElement && document.activeElement !== document.body && document.activeElement !== canvas;
    lastInput = performance.now(); wake();
    const k = e.key;
    if (ui.zoom) {
      if (k === 'Escape' || k === 'Backspace') { e.preventDefault(); zoomOut(); }
      else if (k === 'ArrowDown' || k === 'j') { e.preventDefault(); setCursor(Math.min(N - 1, ui.cursor + 1)); }
      else if (k === 'ArrowUp' || k === 'k') { e.preventDefault(); setCursor(Math.max(0, ui.cursor - 1)); }
      else if (k === 'PageDown') { e.preventDefault(); setCursor(Math.min(N - 1, ui.cursor + visibleRows())); }
      else if (k === 'PageUp') { e.preventDefault(); setCursor(Math.max(0, ui.cursor - visibleRows())); }
      else if (k === 'Home') { e.preventDefault(); setCursor(0); }
      else if (k === 'End') { e.preventDefault(); setCursor(N - 1); }
      else if ((k === 'Enter' || k === ' ') && !inField) { e.preventDefault(); openPost(); }
      return;
    }
    if (inField) return;
    if (k === 'Enter' || k === ' ' || k === 'ArrowDown') { e.preventDefault(); zoomIn(); }
    else if (k === 'ArrowLeft' || k === 'a') { look.yaw = clamp(look.yaw - .35, -YAW_MAX, YAW_MAX); setGoalHome(); }
    else if (k === 'ArrowRight' || k === 'd') { look.yaw = clamp(look.yaw + .35, -YAW_MAX, YAW_MAX); setGoalHome(); }
  });

  /* ───────── 고르기, 줌, 열기 ───────── */
  let prefetchTimer = 0; const prefetched = new Set();
  function setCursor(i) {
    if (!N) return;
    ui.cursor = clamp(i, 0, N - 1); keepInView(); drawMain(); syncBar();
    term.push(`egowa@arch ~ $ cat posts/${String(N - ui.cursor).padStart(2, '0')}.md`, `# ${posts[ui.cursor].t}`); sideDirty = true;
    clearTimeout(prefetchTimer);
    prefetchTimer = setTimeout(() => { const u = href(posts[ui.cursor]); if (prefetched.has(u)) return; prefetched.add(u); const l = document.createElement('link'); l.rel = 'prefetch'; l.href = u; document.head.appendChild(l); }, 250);
  }
  function syncBar() {
    if (!N) return;
    const p = posts[ui.cursor];
    $('#post-k').textContent = `No.${N - ui.cursor}`; $('#post-t').textContent = p.t; $('#post-a').href = href(p);
  }
  function zoomIn() {
    if (ui.zoom) return;
    ui.zoom = true; ui.armed = -1; root.classList.add('reading'); setGoalMonitor(); keepInView(); drawMain(); syncBar(); setHover({ kind: 'none' });
    tip.hidden = true;
  }
  function zoomOut() {
    if (!ui.zoom) return;
    ui.zoom = false; root.classList.remove('reading'); setGoalHome(); drawMain(); hover = null;
  }
  let leaving = false;
  function leave(url) {
    if (!url || leaving) return; leaving = true;
    const t0 = performance.now(), from = finalMat.uniforms.fade.value;
    fadeTo = { t0, from, to: 1, dur: reduce ? 1 : 320, then: () => { location.href = url; } };
    // 화면 속으로 조금 더 들어간다
    if (ui.zoom) goal.pos.addScaledVector(mNormal, -Math.min(.18, goal.pos.distanceTo(mCenter) * .45)), goal.fov = monitorView.fov * .9;
    wake();
  }
  function openPost() { if (N) leave(href(posts[ui.cursor])); }
  let fadeTo = null;
  // 뒤로 가기로 돌아왔을 때(bfcache) 어두운 막을 걷고 모니터 앞에서 다시 시작
  addEventListener('pageshow', e => { if (!e.persisted) return; leaving = false; fadeTo = null; finalMat.uniforms.fade.value = 0; if (ui.zoom) { setGoalMonitor(); cur.pos.copy(goal.pos); cur.fov = goal.fov; } wake(); });
  $('#post-back').addEventListener('click', () => zoomOut());
  $('#post-prev').addEventListener('click', () => setCursor(ui.cursor - 1));
  $('#post-next').addEventListener('click', () => setCursor(ui.cursor + 1));
  $('#post-a').addEventListener('click', e => { if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return; e.preventDefault(); openPost(); });
  $('#hint-open')?.addEventListener('click', () => zoomIn());
  // 키보드·화면낭독기용 숨은 목록: 초점을 받으면 모니터로 다가가 그 글을 고른다
  document.querySelectorAll('#index a[data-i]').forEach(a => a.addEventListener('focus', () => { zoomIn(); setCursor(+a.dataset.i); }));

  /* ───────── 루프 ───────── */
  root.classList.remove('loading'); root.classList.add('ready');
  hitchUntil = performance.now() + 2000;   // 처음 몇 초(셰이더 준비, 텍스처 업로드)는 해상도 판단에서 뺀다
  drawMain(); drawSide(); syncBar(); resize();
  cur.pos.copy(goal.pos); cur.yaw = goal.yaw; cur.pitch = goal.pitch; cur.fov = goal.fov;
  document.fonts.ready.then(() => { drawMain(); drawSide(); });
  const frustum = new Frustum(), pm = new Matrix4(), dir = new Vector3(), tgt = new Vector3();
  function wake() { if (running && !raf) raf = requestAnimationFrame(frame); }
  function frame(now) {
    raf = 0; if (!running) return;
    const dtMs = now - last, dt = Math.min(.05, dtMs / 1000); last = now;
    // 가만히 있으면(4초) 30fps로 쉰다
    const idle = now - lastInput > 4000 && !drag && !fadeTo && Math.abs(goal.yaw - cur.yaw) < 1e-3 && cur.pos.distanceToSquared(goal.pos) < 1e-6;
    if (idle && (skip = !skip)) { raf = requestAnimationFrame(frame); return; }
    if (!idle) adapt(now, dtMs);
    // 손을 뗀 뒤 살짝 미끄러지는 관성
    if (!drag && (Math.abs(look.vyaw) > 1e-3 || Math.abs(look.vpitch) > 1e-3) && !ui.zoom) {
      look.yaw = clamp(look.yaw + look.vyaw * dt, -YAW_MAX, YAW_MAX); look.pitch = clamp(look.pitch + look.vpitch * dt, PITCH_MIN - PITCH0, PITCH_MAX - PITCH0);
      const f = Math.exp(-dt * 5); look.vyaw *= f; look.vpitch *= f; setGoalHome();
    }
    const kPos = 1 - Math.exp(-dt * (reduce ? 30 : ui.zoom || leaving ? 3.6 : 4.2)), kRot = 1 - Math.exp(-dt * (reduce ? 30 : drag ? 18 : 6));
    cur.pos.lerp(goal.pos, kPos); cur.yaw += (goal.yaw - cur.yaw) * kRot; cur.pitch += (goal.pitch - cur.pitch) * kRot; cur.fov += (goal.fov - cur.fov) * kPos;
    camera.position.copy(cur.pos); camera.lookAt(tgt.copy(cur.pos).add(dirOf(cur.yaw, cur.pitch, dir)));
    if (Math.abs(camera.fov - cur.fov) > 1e-3) { camera.fov = cur.fov; camera.updateProjectionMatrix(); }
    camera.updateMatrixWorld();
    updateHD();
    // 마우스가 움직였거나 카메라가 움직이는 동안에만 무엇을 가리키는지 다시 본다 (키보드로 고른 줄을 마우스 위치가 덮어쓰지 않게)
    const camMoving = cur.pos.distanceToSquared(goal.pos) > 1e-6 || Math.abs(goal.yaw - cur.yaw) > 1e-3;
    if (ndc.x < 2 && !drag && (needPick || (camMoving && !ui.zoom))) { needPick = false; setHover(pick()); }
    // 눈에 보이는 것만 갱신
    frustum.setFromProjectionMatrix(pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const glassOn = frustum.intersectsBox(glassBox), sideOn = frustum.intersectsObject(sideMesh);
    ledT -= dt; if (ledT < 0) { ledT = .07; const a = ledCol.array; ledBase.forEach((c, i) => { const on = Math.random() < (i === (ui.zoom ? 14 - (ui.cursor % 15) : -1) ? .45 : .82) ? 1 : .12; a[i * 3] = c[0] * on; a[i * 3 + 1] = c[1] * on; a[i * 3 + 2] = c[2] * on; }); ledCol.needsUpdate = true; }
    tickTerm(dt, sideOn); if (sideOn && sideDirty) { sideDirty = false; drawSide(); }
    minuteT -= dt; if (minuteT < 0) { minuteT = 15; drawMain(); }
    if (fadeTo) { const t = Math.min(1, (now - fadeTo.t0) / fadeTo.dur); finalMat.uniforms.fade.value = fadeTo.from + (fadeTo.to - fadeTo.from) * t * t; if (t >= 1) { const f = fadeTo; fadeTo = null; f.then(); } }
    // 1) 유리가 보이면 바깥만 반 해상도로  2) 장면  3) 번짐  4) 합성
    glass.forEach(g => g.visible = glassOn);
    if (glassOn) { camera.layers.set(1); renderer.setRenderTarget(rtOut); renderer.render(scene, camera); camera.layers.set(0); glassMat.uniforms.time.value = now / 1000; }
    renderer.setRenderTarget(rtScene); renderer.render(scene, camera);
    brightMat.uniforms.t.value = rtScene.texture; brightMat.uniforms.texel.value.set(1 / rtScene.width, 1 / rtScene.height); pass(brightMat, rtA);
    blurMat.uniforms.t.value = rtA.texture; blurMat.uniforms.dir.value.set(1 / rtA.width, 0); pass(blurMat, rtB);
    blurMat.uniforms.t.value = rtB.texture; blurMat.uniforms.dir.value.set(0, 1 / rtA.height); pass(blurMat, rtA);
    downMat.uniforms.t.value = rtA.texture; downMat.uniforms.texel.value.set(1 / rtA.width, 1 / rtA.height); pass(downMat, rtC);
    blurMat.uniforms.t.value = rtC.texture; blurMat.uniforms.dir.value.set(1.5 / rtC.width, 0); pass(blurMat, rtD);
    blurMat.uniforms.t.value = rtD.texture; blurMat.uniforms.dir.value.set(0, 1.5 / rtC.height); pass(blurMat, rtC);
    finalMat.uniforms.time.value = reduce ? 0 : now / 1000; pass(finalMat, null);
    raf = requestAnimationFrame(frame);
  }
  const api = {
    pause() { running = false; if (raf) cancelAnimationFrame(raf); raf = 0; if (hd.on) hideHD(); },
    resume() { if (running) return; running = true; last = performance.now(); lastInput = last; resize(); wake(); },
    // 확인용
    renderer, camera, ui, zoomIn, zoomOut, setCursor, look, setLook(y, p = 0) { look.yaw = y; look.pitch = p; setGoalHome(); cur.yaw = goal.yaw; cur.pitch = goal.pitch; wake(); },
    get pr() { return pr; }
  };
  window.__room = api;
  api.resume();
  return api;
}
