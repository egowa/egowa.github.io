// egowa — 유리 상자 속 작업실. Blender에서 구운 둥글둥글한 방을 바깥에서 내려다보고, 화면·LED·유리만 실시간으로 그린다.
//
// 성능 원칙
//  - 장면은 한 번만 그린다. 방은 구운 텍스처를 바른 묶음 일곱 개, 유리 상자는 판 다섯 장짜리 셰이더 하나다.
//  - 후처리는 직접 짠 짧은 체인(장면 → 밝은 곳 번짐 두 단 + 미니어처 느낌의 위아래 흐림 → 합성 한 번). EffectComposer를 쓰지 않는다.
//  - 해상도는 화면 그대로(최대 2배)에서 시작해, 정말 느릴 때만 한 단계씩 내린다(CSS 1픽셀 아래로는 안 내린다). 모니터 앞에서는 목록만 갱신한다.
//    글 목록(#list)이나 숨은 탭에서는 멈춘다.
//  - 모니터를 줌하면 글 목록은 3D 텍스처 대신 화면 위에 딱 맞춰 얹은 2D 캔버스에 기기 픽셀 그대로 그린다(늘 또렷하게).
//  - 방 형태는 meshopt로 압축하고, 그리기 호출은 프레임당 20회 안쪽.
import {
  WebGLRenderer, Scene, PerspectiveCamera, OrthographicCamera, Color, Vector2, Vector3, Box3,
  Mesh, Points, BufferGeometry, Float32BufferAttribute, PlaneGeometry, MeshBasicMaterial, ShaderMaterial, PointsMaterial,
  TextureLoader, CanvasTexture, WebGLRenderTarget, HalfFloatType, SRGBColorSpace, NoColorSpace,
  AdditiveBlending, CustomBlending, OneFactor, OneMinusSrcAlphaFactor, DoubleSide, NoToneMapping, MathUtils, Raycaster, LinearFilter, LoadingManager
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const $ = q => document.querySelector(q);
const root = document.documentElement;
const ASSETS = root.dataset.assets || 'assets/';
const VQ = root.dataset.v ? '?v=' + root.dataset.v : '';   // 방 파일 한 벌의 판 번호 (첫 화면의 미리 받기 주소와 같아야 한다)
const posts = JSON.parse($('#posts-data').textContent);
const LINKS = JSON.parse(($('#links-data') || { textContent: '{}' }).textContent);
const BASE = root.dataset.base || 'https://egowa.github.io/posts/';
const href = p => p.u || BASE + encodeURIComponent(p.s) + '/';
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = MathUtils.clamp;

let webgl;
function webglOK() {
  if (webgl === undefined) {
    try { webgl = !!$('#room').getContext('webgl2', { alpha: false, depth: false, stencil: false, antialias: false, powerPreference: 'high-performance' }); }
    catch { webgl = false; }
  }
  return webgl;
}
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
if (location.hash === '#list') goStatic('#list');
else if (!webglOK()) goStatic('no webgl2');
else goRoom();

async function boot() {
  root.classList.add('loading');
  const bar = $('#load i');
  const meta = await (await fetch(ASSETS + 'scene.json' + VQ)).json();
  const V = a => new Vector3(...a);
  let raf = 0, running = false, last = performance.now(), nextLED = 0, hitchUntil = 0;
  let mainDirty = true, viewDirty = true, timer = 0, minute = -1;
  const rad = MathUtils.degToRad;

  /* ───────── 렌더러, 장면 ───────── */
  const canvas = $('#room');
  // 기본 프레임버퍼는 마지막 합성 한 번만 받으므로 안티앨리어싱을 끈다 (MSAA는 장면 렌더 타깃에서만)
  const renderer = new WebGLRenderer({ canvas, antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' });
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = NoToneMapping;
  const gl = renderer.getContext();
  const scene = new Scene();
  scene.background = new Color('#131624');
  const camera = new PerspectiveCamera(meta.camera.vfov, 1, .05, 200);
  const ANISO = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  /* ───────── 불러오기 (진행률 표시) ───────── */
  const manager = new LoadingManager();
  manager.onProgress = (_, done, total) => { bar.style.width = `${Math.round(done / total * 100)}%`; };
  const tl = new TextureLoader(manager);
  const loadTex = (name, flip = false, srgb = true) => new Promise((res, rej) => tl.load(ASSETS + name + VQ, t => { t.flipY = flip; t.colorSpace = srgb ? SRGBColorSpace : NoColorSpace; t.anisotropy = ANISO; res(t); }, undefined, rej));
  const GROUPS = meta.bake_groups || ['shell', 'floor', 'desk'];
  // 휴대폰(터치 위주이거나 화면이 작은 기기)은 큰 라이트맵 대신 절반 크기 판을 받는다 (첫 화면 미리 받기와 같은 규칙)
  const SMALL = matchMedia('(pointer: coarse)').matches || Math.min(screen.width, screen.height) < 700;
  const texName = g => (SMALL && (meta.mobile_tex || []).includes(g)) ? `bake_${g}_m.webp` : `bake_${g}.webp`;
  const loader = new GLTFLoader(manager); loader.setMeshoptDecoder(MeshoptDecoder);
  const [gltf, ...tBaked] = await Promise.all([loader.loadAsync(ASSETS + 'room.glb' + VQ), ...GROUPS.map(g => loadTex(texName(g)))]);
  const baked = Object.fromEntries(GROUPS.map((g, i) => ['baked_' + g, tBaked[i]]));
  let chair = null;   // 모니터로 다가갈 때 시야를 가리지 않게 흐리게 지운다
  // 구운 텍스처는 화면보다 촘촘해서 밉맵으로 줄여 읽는데, 그러면 작은 UV 섬(잎, 소품) 가장자리에 이웃 섬 색이 스민다. 한 단계쯤 또렷한 쪽으로 읽는다
  const sharpen = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <map_fragment>', '#ifdef USE_MAP\n\tdiffuseColor *= texture2D( map, vMapUv, -0.8 );\n#endif'); };
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    const key = Object.keys(baked).find(k => o.name.startsWith(k) || (o.parent && o.parent.name.startsWith(k)));
    o.material = new MeshBasicMaterial({ map: baked[key] || null, color: baked[key] ? 0xffffff : 0x111111 });
    o.material.onBeforeCompile = sharpen;
    // 탁자의 네 모서리가 보이는 세로 화면에서도 나뭇결을 배경에 부드럽게 잇는다.
    if (key === 'baked_table') {
      // 화면을 덮는 탁자는 다른 불투명 물체 뒤에 그려, 가려진 픽셀의 셰이딩을 피한다.
      o.renderOrder = 1;
      o.material.onBeforeCompile = sh => {
        sharpen(sh);
        sh.uniforms.backdrop = { value: scene.background };
        sh.vertexShader = 'varying vec2 tableXZ;\n' + sh.vertexShader.replace('#include <begin_vertex>',
          '#include <begin_vertex>\ntableXZ = (modelMatrix * vec4(position, 1.)).xz;');
        sh.fragmentShader = 'varying vec2 tableXZ; uniform vec3 backdrop;\n' + sh.fragmentShader.replace('#include <color_fragment>',
          '#include <color_fragment>\ndiffuseColor.rgb = mix(diffuseColor.rgb, backdrop, smoothstep(1.9, 3.57, length(tableXZ)));');
      };
    }
    o.matrixAutoUpdate = false; o.updateMatrix();
    if (key === 'baked_chair') chair = o;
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
  const hd = { cv: $('#screen-hd'), on: false, d: null };
  if (!hd.cv) { hd.cv = document.createElement('canvas'); hd.cv.id = 'screen-hd'; hd.cv.setAttribute('aria-hidden', 'true'); canvas.after(hd.cv); }

  /* ───────── 유리 상자: 판 다섯 장(옆 넷, 위 하나). 보는 각도에 따라 비치는 가짜 방 불빛, 비스듬한 빛줄기, 모서리 반짝임 ───────── */
  const [c0, c1] = meta.case.map(V);
  const P = (x, y, z) => [x ? c1.x : c0.x, y ? c1.y : c0.y, z ? c1.z : c0.z];
  const panes = [   // 네 귀퉁이(왼아래부터 반시계)와 바깥 방향
    [P(1, 0, 1), P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), [1, 0, 0]], [P(0, 0, 0), P(0, 0, 1), P(0, 1, 1), P(0, 1, 0), [-1, 0, 0]],
    [P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1), [0, 0, 1]], [P(1, 0, 0), P(0, 0, 0), P(0, 1, 0), P(1, 1, 0), [0, 0, -1]],
    [P(0, 1, 1), P(1, 1, 1), P(1, 1, 0), P(0, 1, 0), [0, 1, 0]]
  ];
  const gp = [], gu = [], gn = [], gs = [];
  for (const [a, b, c, d, n] of panes) {
    const w = V(a).distanceTo(V(b)), h = V(a).distanceTo(V(d));
    gp.push(...a, ...b, ...c, ...a, ...c, ...d); gu.push(0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1);
    for (let i = 0; i < 6; i++) { gn.push(...n); gs.push(w, h); }
  }
  const glassGeo = new BufferGeometry();
  glassGeo.setAttribute('position', new Float32BufferAttribute(gp, 3)); glassGeo.setAttribute('uv', new Float32BufferAttribute(gu, 2));
  glassGeo.setAttribute('normal', new Float32BufferAttribute(gn, 3)); glassGeo.setAttribute('size', new Float32BufferAttribute(gs, 2));
  const glassMat = new ShaderMaterial({
    uniforms: { k: { value: 1 } }, transparent: true, depthWrite: false, side: DoubleSide,
    blending: CustomBlending, blendSrc: OneFactor, blendDst: OneMinusSrcAlphaFactor,
    vertexShader: `attribute vec2 size; varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying vec2 vSize;
      void main(){ vUv = uv; vSize = size; vN = normal; vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform float k; varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying vec2 vSize;
      // 상자가 놓인 (보이지 않는) 방: 어둑한 천장, 뒤쪽의 푸르스름한 창, 옆쪽의 따뜻한 문틈
      vec3 env(vec3 r){
        vec3 c = mix(vec3(.004, .003, .003), vec3(.03, .028, .034), smoothstep(-.2, .8, r.y));
        if (r.z < -.05) { vec2 q = (r.xy / -r.z - vec2(-.5, .85)) / vec2(.62, .42);
          float box = (1. - smoothstep(.8, 1., abs(q.x))) * (1. - smoothstep(.76, 1., abs(q.y)));
          c += vec3(.5, .62, 1.) * 1.5 * box * smoothstep(.02, .07, abs(q.x)) * smoothstep(.02, .08, abs(q.y + .1)); }
        if (r.x < -.05) { vec2 q = (r.zy / -r.x - vec2(.3, .6)) / vec2(.3, .5);
          c += vec3(1., .72, .45) * .5 * (1. - smoothstep(.7, 1., abs(q.x))) * (1. - smoothstep(.8, 1., abs(q.y))); }
        return c;
      }
      void main(){
        vec3 Vd = normalize(cameraPosition - vW), N = normalize(vN); float d = dot(N, Vd); if (d < 0.) { N = -N; d = -d; }
        float F = .04 + .96 * pow(1. - d, 5.);
        vec3 c = env(reflect(-Vd, N)) * F * .62;
        // 비스듬한 빛줄기 두 가닥: 보는 방향에 따라 미끄러진다
        float s = fract((vUv.x * vSize.x * .55 + vUv.y * vSize.y * .4 + dot(Vd, vec3(.7, .3, -.6)) * 1.5) * .42 + .32);
        float band = smoothstep(.38, .47, s) * (1. - smoothstep(.5, .62, s)) + .6 * smoothstep(.7, .74, s) * (1. - smoothstep(.76, .8, s));
        c += vec3(1., .97, .92) * band * (.002 + F * .027);
        // 판이 만나는 모서리: 가는 밝은 선과 옅은 번짐
        float e = min(min(vUv.x, 1. - vUv.x) * vSize.x, min(vUv.y, 1. - vUv.y) * vSize.y);
        float line = 1. - smoothstep(.0, .013, e), halo = 1. - smoothstep(0., .14, e);
        c += vec3(1., .96, .9) * (line * .082 + halo * halo * .011);
        gl_FragColor = vec4(c * k, (.012 + F * .22) * k);
      }`
  });
  const glass = new Mesh(glassGeo, glassMat); glass.renderOrder = 10; glass.matrixAutoUpdate = false; glass.frustumCulled = false; scene.add(glass);

  /* ───────── 랙 LED: 점 하나짜리 그리기 한 번 ───────── */
  const ledTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.2, 'rgba(255,255,255,.8)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new CanvasTexture(c); })();
  // 랙 장비 LED (파랑 0, 초록 1)
  const ledGeo = new BufferGeometry();
  const LEDS = meta.leds || [];
  ledGeo.setAttribute('position', new Float32BufferAttribute(LEDS.flatMap(p => [p[0], p[1], p[2] + .004]), 3));   // 랙 앞면(남쪽 = +z)에서 살짝 띄운다
  const ledBase = LEDS.map(p => [[.25, .55, 1], [.35, 1, .5], [1, .75, .29]][p[3]] || [.35, 1, .5]);
  const ledCol = new Float32BufferAttribute(ledBase.flat(), 3); ledGeo.setAttribute('color', ledCol);
  const leds = new Points(ledGeo, new PointsMaterial({ map: ledTex, size: .017, vertexColors: true, blending: AdditiveBlending, depthWrite: false, transparent: true }));
  leds.matrixAutoUpdate = false; scene.add(leds);

  /* ───────── 후처리: 장면 → 밝은 곳 1/4 · 1/8 번짐 + 위아래 흐림 → 합성(비네팅, 필름 입자, sRGB) ───────── */
  const isMobile = matchMedia('(pointer: coarse)').matches;
  // 자판, 전선, 꼬마전구처럼 몇 픽셀짜리 도형이 카메라가 조금만 움직여도 깜빡이지 않게 장면은 MSAA로 그린다.
  // 해상도가 높을 때(기기 배율 1.75 이상)는 2배, 낮을 때는 4배: 내장 그래픽에서도 버틸 만큼만 쓴다 (applySize 에서 정한다)
  // 부동소수점 렌더 타깃을 지원하지 않는 기기는 기본 RGBA8로 그린다.
  const targetFormat = gl.getExtension('EXT_color_buffer_float') ? { type: HalfFloatType } : {};
  // 후처리는 색상만 읽는다. 깊이 테스트는 유지하고 MSAA 깊이 버퍼 복사만 생략한다.
  const rtScene = new WebGLRenderTarget(4, 4, { ...targetFormat, samples: 2, resolveDepthBuffer: false });
  const rtA = new WebGLRenderTarget(4, 4, { ...targetFormat, depthBuffer: false }), rtB = rtA.clone(), rtC = rtA.clone(), rtD = rtA.clone(), rtS = rtA.clone(), rtT = rtA.clone();
  [rtA, rtB, rtC, rtD, rtS, rtT].forEach(r => { r.texture.minFilter = r.texture.magFilter = LinearFilter; r.texture.generateMipmaps = false; });
  const fsCam = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const fsQuad = new Mesh(new PlaneGeometry(2, 2));
  // 중앙부는 합성식에서 흐림 가중치가 0이다. 위·아래 두 띠만 한 번에 그리고
  // 세로 블러와 선형 필터가 경계 너머를 읽는 거리까지 여유를 둔다.
  const bands = new BufferGeometry();
  bands.setIndex([0, 1, 2, 2, 1, 3, 4, 5, 6, 6, 5, 7]);
  const softQuad = new Mesh(bands, fsQuad.material);
  softQuad.frustumCulled = false;
  function sizeBands(height) {
    const pad = 9 / height;
    const low = Math.min(.52, .275 + pad), high = Math.max(.52, .765 - pad);
    const pos = [], uv = [];
    for (const v of [0, low, high, 1]) {
      pos.push(-1, v * 2 - 1, 0, 1, v * 2 - 1, 0);
      uv.push(0, v, 1, v);
    }
    bands.dispose();
    bands.setAttribute('position', new Float32BufferAttribute(pos, 3));
    bands.setAttribute('uv', new Float32BufferAttribute(uv, 2));
  }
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
  // 정확히 2:1이면 선형 필터 한 번이 이웃 네 픽셀의 평균이다.
  const halfMat = new ShaderMaterial({
    uniforms: { t: { value: null } }, vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D t; varying vec2 vUv;
      void main(){ gl_FragColor = texture2D(t, vUv); }`
  });
  const downMat = new ShaderMaterial({
    uniforms: { t: { value: null }, texel: { value: new Vector2() } }, vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D t; uniform vec2 texel; varying vec2 vUv;
      void main(){ gl_FragColor = vec4((texture2D(t, vUv + texel * vec2(-.5)).rgb + texture2D(t, vUv + texel * vec2(.5)).rgb + texture2D(t, vUv + texel * vec2(-.5, .5)).rgb + texture2D(t, vUv + texel * vec2(.5, -.5)).rgb) * .25, 1.); }`
  });
  const finalMat = new ShaderMaterial({
    uniforms: { tScene: { value: rtScene.texture }, tSoft: { value: rtS.texture }, tB1: { value: rtA.texture }, tB2: { value: rtC.texture }, time: { value: 0 }, aspect: { value: 1 }, fade: { value: 0 }, tilt: { value: 0 } },
    vertexShader: VS, depthTest: false, depthWrite: false,
    fragmentShader: `uniform sampler2D tScene, tSoft, tB1, tB2; uniform float time, aspect, fade, tilt; varying vec2 vUv;
      float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      void main(){
        // 미니어처 사진처럼 화면 위아래를 살짝 흐린다 (틸트 시프트). 모니터로 다가가면 꺼진다
        float ts = smoothstep(.245, .59, abs(vUv.y - .52)) * tilt;
        vec3 c = texture2D(tScene, vUv).rgb; if (ts > .002) c = mix(c, texture2D(tSoft, vUv).rgb, ts);
        c += texture2D(tB1, vUv).rgb * .2 + texture2D(tB2, vUv).rgb * .17;
        vec2 q = (vUv - .5) * vec2(aspect, 1.);
        c *= 1. - .59 * smoothstep(.28, 1.15, length(q));
        c = mix(c, vec3(.003, .0023, .002), fade);
        gl_FragColor = vec4(c, 1.);
        #include <colorspace_fragment>
        gl_FragColor.rgb += (rnd(vUv * 1000. + fract(time) * 37.) - .5) * .008;
      }`
  });
  function pass(mat, target) {
    const mesh = target === rtS || target === rtT ? softQuad : fsQuad;
    mesh.material = mat; renderer.setRenderTarget(target); renderer.render(mesh, fsCam);
  }
  function downsample(src, dst) {
    const mat = src.width === dst.width * 2 && src.height === dst.height * 2 ? halfMat : downMat;
    mat.uniforms.t.value = src.texture;
    if (mat === downMat) mat.uniforms.texel.value.set(1 / src.width, 1 / src.height);
    pass(mat, dst);
  }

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
  // 같은 프레임에 들어온 입력은 최종 상태 한 번만 그린다.
  function drawMain() { mainDirty = true; wake(); }
  function flushMain() {
    if (!mainDirty) return;
    if (hd.on) paintHD(hd.d);
    else {
      paint(mainCv); mainTex.needsUpdate = true;
      hitchUntil = performance.now() + 300;
    }
    mainDirty = false;
  }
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
    let hx = bx + 56;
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
  function tickTerm(now) {
    if (now < termTimer) return;
    termTimer = now + 800 + Math.random() * 1600;
    const t = new Date(); const ts = `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}:${String(t.getSeconds()).padStart(2, '0')}`;
    term.push(Math.random() < .08 ? `${ts} BLOCK ads.example.net` : `${ts} query ${domains[Math.random() * domains.length | 0]} A`);
    if (term.length > 80) term.splice(1, term.length - 60);
    sideDirty = true;
  }
  let sideDirty = false;

  /* ───────── 카메라: 상자 둘레를 조금 돌려 보고(끌기), 모니터를 누르면 화면 앞으로 다가간다 ───────── */
  const CAM = meta.camera, target = V(CAM.target);
  const YAW_SPAN = rad(42), EL_MIN = rad(10), EL_MAX = rad(58), ZOOM_MAX = 2.4, MON_FOV = 40;
  // orb: 지금 둘레 자리, og: 가려는 자리 (끌기·휠·키보드가 og를 바꾸고 orb가 부드럽게 따라간다)
  const orb = { yaw: CAM.yaw, el: CAM.el, zoom: 1 }, og = { yaw: CAM.yaw, el: CAM.el, zoom: 1, vyaw: 0, vel: 0 };
  const clampOrbit = () => { og.yaw = clamp(og.yaw, CAM.yaw - YAW_SPAN, CAM.yaw + YAW_SPAN); og.el = clamp(og.el, EL_MIN, EL_MAX); og.zoom = clamp(og.zoom, 1, ZOOM_MAX); };
  // 상자와 받침이 통째로 들어오는 거리 (target에서 가장 먼 귀퉁이를 감싸는 공 기준)
  const fitR = Math.max(...[0, 1, 2, 3, 4, 5, 6, 7].map(i => new Vector3(i & 1 ? c1.x : c0.x, i & 2 ? c1.y : c0.y - .2, i & 4 ? c1.z : c0.z).distanceTo(target))) + .12;
  let fitDist = CAM.dist, portrait = false;
  let zm = 0, push = 0, swayAmp = 0;   // zm: 0 방 전체 ↔ 1 모니터 앞, push: 글을 열 때 화면 속으로 조금 더
  const mCenter = mc[0].clone().add(mc[2]).multiplyScalar(.5);
  const mNormal = new Vector3().subVectors(mc[1], mc[0]).cross(new Vector3().subVectors(mc[3], mc[0])).normalize();
  const mHeight = mc[0].distanceTo(mc[3]);
  const monitorView = { pos: new Vector3(), look: new Vector3() };
  function fitMonitor() {
    // 화면 폭(또는 높이)이 뷰포트를 거의 채우도록 거리를 잡는다. 아래쪽 버튼 줄 자리는 비워 둔다.
    const vf = rad(MON_FOV), hf = 2 * Math.atan(Math.tan(vf / 2) * camera.aspect);
    const fill = portrait ? .98 : .9, uiPad = innerHeight > 0 ? (innerHeight - 88) / innerHeight : 1;
    const dW = screenW / 2 / fill / Math.tan(hf / 2), dH = mHeight / 2 / (.94 * uiPad) / Math.tan(vf / 2);
    const d = Math.max(dW, dH, .3);
    // 화면을 정면에서 본다(기울이지 않는다). 휴대폰 세로 화면은 화면을 위쪽으로 올려 아래 버튼 줄과 겹치지 않게
    const shift = portrait ? -Math.tan(vf / 2) * d * .12 : -Math.tan(vf / 2) * d * .03;
    monitorView.pos.copy(mCenter).addScaledVector(mNormal, d); monitorView.pos.y += shift;
    monitorView.look.copy(mCenter); monitorView.look.y += shift;
    // 줌했을 때 화면 위 글자 크기를 보고 넓은/좁은 구성을 고른다
    const onScreenW = screenW / (2 * d * Math.tan(hf / 2)) * innerWidth;
    const layout = onScreenW >= 820 ? 'wide' : 'compact';
    if (layout !== ui.layout) { ui.layout = layout; keepInView(); drawMain(); }
  }
  const homePos = new Vector3(), monPos = new Vector3(), lookPt = new Vector3();
  function placeCamera(now) {
    const sway = swayAmp * Math.sin(now / 1000 * .3) * .035;
    const yaw = orb.yaw + sway, el = orb.el, d = fitDist / orb.zoom;
    homePos.set(Math.cos(el) * Math.sin(yaw), Math.sin(el), Math.cos(el) * Math.cos(yaw)).multiplyScalar(d).add(target);
    const e = zm * zm * zm * (zm * (zm * 6 - 15) + 10);   // smootherstep
    monPos.copy(monitorView.pos).addScaledVector(mNormal, -Math.min(.18, monitorView.pos.distanceTo(monitorView.look) * .45) * push);
    // 멀리서 가까이 갈 때 화면이 일정한 빠르기로 커지도록, 거리의 로그를 따라 움직인다
    const r = clamp(monPos.distanceTo(mCenter) / Math.max(homePos.distanceTo(mCenter), 1e-3), .001, .999);
    const f = e <= 0 ? 0 : e >= 1 ? 1 : (1 - Math.pow(r, e)) / (1 - r);
    camera.position.lerpVectors(homePos, monPos, f);
    lookPt.lerpVectors(target, monitorView.look, Math.min(1, f * 1.08));
    camera.lookAt(lookPt);
    const fov = CAM.vfov + (MON_FOV * (1 - .1 * push) - CAM.vfov) * e, dc = camera.position.distanceTo(target);
    const near = clamp(dc - 4.5, .05, 50), far = dc + 14;
    if (Math.abs(camera.fov - fov) > 1e-3 || Math.abs(camera.near - near) > 1e-3) { camera.fov = fov; camera.near = near; camera.far = far; camera.updateProjectionMatrix(); }
    camera.updateMatrixWorld();
    return e;
  }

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
    if (renderer.getPixelRatio() !== pr) renderer.setPixelRatio(pr);
    renderer.setSize(w, h, false);
    viewDirty = true;
    const W = Math.max(1, Math.round(w * pr)), H = Math.max(1, Math.round(h * pr));
    const msaa = isMobile || pr >= 1.75 ? 2 : 4;
    if (rtScene.samples !== msaa) { rtScene.samples = msaa; rtScene.dispose(); }
    rtScene.setSize(W, H);
    const qw = Math.max(1, W >> 2), qh = Math.max(1, H >> 2), ew = Math.max(1, W >> 3), eh = Math.max(1, H >> 3);
    rtA.setSize(qw, qh); rtB.setSize(qw, qh); rtC.setSize(ew, eh); rtD.setSize(ew, eh);
    const softScale = SMALL ? 2 : 1;
    rtS.setSize(Math.max(1, W >> softScale), Math.max(1, H >> softScale));
    rtT.setSize(rtS.width, rtS.height);
    sizeBands(rtS.height);
    finalMat.uniforms.aspect.value = w / h;
    // 모니터 텍스처 해상도는 창 크기와 기기 배율로만 정한다 (3D 해상도가 바뀔 때마다 바꾸지 않는다).
    // 크기가 바뀌면 GPU 쪽 텍스처를 새로 만들어야 한다 — 안 그러면 예전 크기 그림이 겹쳐 남는다.
    const want = clamp(Math.round(innerWidth * DPR * .9 / 256) * 256, 1280, 2560);
    if (want !== mainCv.width) { mainCv.width = want; mainCv.height = Math.round(want * 9 / 16); mainTex.dispose(); drawMain(); }
    hitchUntil = performance.now() + 500;
  }
  function resize() {
    camera.aspect = innerWidth / innerHeight; portrait = camera.aspect < 1.15;
    // 상자가 화면에 통째로 들어오는 거리: 세로·가로 시야 중 좁은 쪽에 맞춘다 (가로 화면은 위아래 HUD 자리만큼 조금 더 물러선다)
    const vf = rad(CAM.vfov), hf = 2 * Math.atan(Math.tan(vf / 2) * camera.aspect);
    fitDist = fitR * (portrait ? .93 : .84) / Math.sin(Math.min(vf * (portrait ? 1 : .92), hf) / 2);
    camera.updateProjectionMatrix();
    fitMonitor(); applySize();
  }
  let pendingResize = false;
  addEventListener('resize', () => { pendingResize = true; wake(); });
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
  // 카메라가 모니터 앞에 멈추면 네 귀퉁이를 투영한 자리에 2D 캔버스를 얹는다.
  // 캔버스 크기는 투영된 크기 × 기기 배율이라 글자가 기기 픽셀 그대로 찍힌다. 마우스는 그대로 3D 캔버스가 받는다.
  const pv = new Vector3();
  const toPx = p => { pv.copy(p).project(camera); return [(pv.x + 1) / 2 * innerWidth, (1 - pv.y) / 2 * innerHeight]; };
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
      g.addColorStop(i / 10, `rgba(0,0,0,${1 - k / 255})`);
    }
    // 검은색을 기존 픽셀 위에만 합성해 같은 밝기를 얻고 별도의 화면 마스크를 생략한다.
    x.globalCompositeOperation = 'source-atop'; x.fillStyle = g; x.fillRect(0, 0, bw, bh);
    // 화면을 가리는 물체(포스트잇) 자리는 비워 3D 장면이 보이게
    x.globalCompositeOperation = 'destination-out';
    for (const box of occluders) {
      const pts = hull(box.map(p => toB(toPx(p))));
      x.beginPath(); pts.forEach(([p, q], i) => i ? x.lineTo(p, q) : x.moveTo(p, q)); x.closePath(); x.fill(); x.lineWidth = 2; x.stroke();
    }
    x.globalCompositeOperation = 'source-over';
    hd.cv.style.transform = `translate(${L}px, ${T}px)`;
  }
  function hull(P) {   // 볼록 껍질 (monotone chain)
    P = P.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]), lo = [], up = [];
    for (const p of P) { while (lo.length >= 2 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
    for (const p of P.reverse()) { while (up.length >= 2 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
    return lo.slice(0, -1).concat(up.slice(0, -1));
  }
  function updateHD() {
    if (zm !== 1 || !ui.zoom || leaving) { if (hd.on) hideHD(); return; }
    if (hd.on && !viewDirty) return;
    hd.d = scrWorld.map(toPx);
    hd.on = mainDirty = true;
    hd.cv.style.transition = 'opacity .14s'; hd.cv.style.opacity = '1';
  }
  function hideHD() {
    hd.on = false; mainDirty = true;
    hd.cv.style.transition = 'none'; hd.cv.style.opacity = '0';
  }

  /* ───────── 눌러서 가는 물건들 ───────── */
  const HB = meta.hotspots || {}, hbox = (k, pad = .02) => new Box3(V(HB[k][0]), V(HB[k][1])).expandByScalar(pad);
  const hot = [
    { id: 'monitor', box: new Box3().setFromObject(mainMesh).expandByScalar(.04), tip: ['모니터', '글 목록 보기'], go: () => zoomIn() },
    HB.bookcase && LINKS.tags && { id: 'bookcase', box: hbox('bookcase'), tip: ['책장', '주제별로 보기'], go: () => leave(LINKS.tags) },
    HB.about && LINKS.about && { id: 'about', box: hbox('about'), tip: ['화이트보드', '소개'], go: () => leave(LINKS.about) },
    HB.github && LINKS.github && { id: 'github', box: hbox('github'), tip: ['서버 랙', 'GitHub'], go: () => leave(LINKS.github) }
  ].filter(Boolean);

  /* ───────── 상호작용 ───────── */
  const ray = new Raycaster(), ndc = new Vector2(9, 9), hit = new Vector3();
  let needPick = false, hover = null, drag = null, pinch = null, lastInput = performance.now(), touchy = isMobile;
  const pointers = new Map();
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
  const pinchDist = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  canvas.addEventListener('pointerdown', e => {
    touchy = e.pointerType !== 'mouse'; lastInput = performance.now(); wake();
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 2 && !ui.zoom) { pinch = { d: pinchDist(), z: og.zoom }; if (drag) drag.moved = true; return; }   // 두 손가락: 벌려서 가까이
    if (ui.zoom) wheelAcc = 0;
    drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, t: performance.now(), moved: false, id: e.pointerId };
    og.vyaw = og.vel = 0;
  });
  addEventListener('pointermove', e => {
    if (!running || (!drag && e.target !== canvas)) return;
    lastInput = performance.now(); wake();
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && pointers.size === 2) { og.zoom = pinch.z * pinchDist() / Math.max(pinch.d, 1); clampOrbit(); return; }
    if (e.target === canvas && !drag) {
      setNdc(e); needPick = true;
      if (!touchy && !ui.zoom) tip.style.transform = `translate(${e.clientX + 16}px, ${e.clientY + 18}px)`;
    }
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY;
    if (!drag.moved && Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 6) { drag.moved = true; canvas.setPointerCapture?.(e.pointerId); canvas.style.cursor = 'grabbing'; tip.hidden = true; }
    if (!drag.moved) return;
    if (ui.zoom) {
      if (touchy && pointers.size === 1 && hd.on) {
        const rowHeight = ui.layout === 'wide' ? 50 : 39;
        scrollRows(-dy * LAYOUT[ui.layout].H / Math.max(1, hd.d[3][1] - hd.d[0][1]) / rowHeight);
      }
      needPick = false;
      return;
    }
    // 끌면 상자를 잡아 돌리는 느낌: 오른쪽으로 끌면 앞면이 오른쪽으로, 아래로 끌면 윗면이 보인다
    const k = 2.6 / Math.max(innerWidth, 480) / Math.sqrt(orb.zoom);
    og.yaw -= dx * k; og.el += dy * k; clampOrbit();
    const dt = Math.max(8, performance.now() - drag.t) / 1000; drag.t = performance.now();
    og.vyaw = -dx * k / dt; og.vel = dy * k / dt;
  });
  const endPointer = e => {
    pointers.delete(e.pointerId); if (pointers.size < 2) pinch = null;
    if (!drag || drag.id !== e.pointerId) return null;
    const d = drag; drag = null; canvas.style.cursor = ''; return d;
  };
  addEventListener('pointercancel', endPointer);
  addEventListener('pointerup', e => {
    const d = endPointer(e); if (!d) return;
    if (d.moved) { if (performance.now() - d.t > 80) og.vyaw = og.vel = 0; return; }
    og.vyaw = og.vel = 0;
    if (e.target !== canvas) return;
    setNdc(e); const r = pick();
    if (ui.zoom) {
      if (r.kind === 'row') {
        setCursor(r.i);
        if (touchy && ui.armed !== r.i) ui.armed = r.i;
        else openPost();
      }
      else if (r.kind === 'btn') openPost();
      else if (r.kind === 'none') zoomOut();
    } else if (r.kind === 'hot') r.h.go();
  });
  canvas.addEventListener('pointerleave', () => { if (!drag) { ndc.set(9, 9); setHover({ kind: 'none' }); } });
  canvas.addEventListener('wheel', e => {
    e.preventDefault(); lastInput = performance.now(); wake();
    if (ui.zoom) {
      scrollRows(e.deltaMode === 2 ? e.deltaY * visibleRows() : e.deltaMode === 1 ? e.deltaY : e.deltaY / 50);
      return;
    }
    // 휠: 상자에 가까이·멀리 (옆으로 굴리면 돌린다)
    directWheel = e.deltaMode === 0 && Math.max(Math.abs(e.deltaX), Math.abs(e.deltaY)) < 50;
    if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) og.yaw += e.deltaX * .0015;
    else og.zoom *= Math.exp(-e.deltaY * (e.deltaMode === 1 ? .05 : .0016));
    clampOrbit();
  }, { passive: false });
  let wheelAcc = 0, directWheel = false;
  function scrollRows(rows) {
    if (Math.sign(rows) !== Math.sign(wheelAcc)) wheelAcc = 0;
    wheelAcc += rows;
    const step = Math.trunc(wheelAcc + Math.sign(wheelAcc) * 1e-8);
    if (!step) return;
    wheelAcc -= step;
    const count = visibleRows(), top = clamp(ui.top + step, 0, Math.max(0, N - count));
    if (top === ui.top) return;
    ui.top = top; ui.armed = -1;
    const cursor = clamp(ui.cursor, top, top + count - 1);
    if (cursor !== ui.cursor) { ui.cursor = cursor; syncBar(); }
    drawMain();
  }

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
    if (k === 'Enter' || k === ' ') { e.preventDefault(); zoomIn(); }
    else if (k === 'ArrowLeft' || k === 'a') { og.yaw -= .28; clampOrbit(); }
    else if (k === 'ArrowRight' || k === 'd') { og.yaw += .28; clampOrbit(); }
    else if (k === 'ArrowUp' || k === 'w') { e.preventDefault(); og.el += .16; clampOrbit(); }
    else if (k === 'ArrowDown' || k === 's') { e.preventDefault(); og.el -= .16; clampOrbit(); }
    else if (k === '+' || k === '=') { og.zoom *= 1.25; clampOrbit(); }
    else if (k === '-') { og.zoom /= 1.25; clampOrbit(); }
  });

  /* ───────── 고르기, 줌, 열기 ───────── */
  let prefetchTimer = 0; const prefetched = new Set();
  function setCursor(i) {
    if (!N || ui.cursor === clamp(i, 0, N - 1)) return;
    ui.cursor = clamp(i, 0, N - 1); keepInView(); drawMain(); syncBar();
    term.push(`egowa@arch ~ $ cat posts/${String(N - ui.cursor).padStart(2, '0')}.md`, `# ${posts[ui.cursor].t}`); sideDirty = true;
    if (term.length > 80) term.splice(1, term.length - 60);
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
    wheelAcc = 0; og.vyaw = og.vel = 0;
    ui.zoom = true; ui.armed = -1; root.classList.add('reading'); keepInView(); drawMain(); syncBar(); setHover({ kind: 'none' });
    tip.hidden = true;
  }
  function zoomOut() {
    if (!ui.zoom) return;
    ui.zoom = false; ui.hoverBtn = false; root.classList.remove('reading'); drawMain(); hover = null;
  }
  let leaving = false;
  function leave(url) {
    if (!url || leaving) return; leaving = true;
    const t0 = performance.now(), from = finalMat.uniforms.fade.value;
    fadeTo = { t0, from, to: 1, dur: reduce ? 1 : 320, then: () => { location.href = url; } };
    wake();
  }
  function openPost() { if (N) leave(href(posts[ui.cursor])); }
  let fadeTo = null;
  // 뒤로 가기로 돌아왔을 때(bfcache) 어두운 막을 걷고 모니터 앞에서 다시 시작
  addEventListener('pageshow', e => { if (!e.persisted) return; leaving = false; fadeTo = null; finalMat.uniforms.fade.value = 0; push = 0; if (ui.zoom) zm = 1; wake(); });
  $('#post-back').addEventListener('click', () => zoomOut());
  $('#post-prev').addEventListener('click', () => setCursor(ui.cursor - 1));
  $('#post-next').addEventListener('click', () => setCursor(ui.cursor + 1));
  $('#post-a').addEventListener('click', e => { if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return; e.preventDefault(); openPost(); });
  $('#hint-open')?.addEventListener('click', () => zoomIn());
  // 키보드·화면낭독기용 숨은 목록: 초점을 받으면 모니터로 다가가 그 글을 고른다
  document.querySelectorAll('#index a[data-i]').forEach(a => a.addEventListener('focus', () => { zoomIn(); setCursor(+a.dataset.i); }));

  /* ───────── 루프 ───────── */
  root.classList.remove('loading'); root.classList.add('ready');
  drawSide(); syncBar();
  document.fonts.ready.then(() => { drawMain(); sideDirty = true; });
  const chairMat = chair && chair.material;
  function wake() {
    if (timer) { clearTimeout(timer); timer = 0; }
    if (running && !raf) raf = requestAnimationFrame(frame);
  }
  function checkPointer(moving) {
    if (ndc.x < 2 && !drag && (needPick || (moving && !ui.zoom))) {
      needPick = false; setHover(pick());
    }
  }
  function frame(now) {
    raf = 0; if (!running) return;
    if (pendingResize) { pendingResize = false; resize(); }
    const currentMinute = Math.floor(Date.now() / 60000);
    if (minute !== currentMinute) { minute = currentMinute; mainDirty = true; }

    // 모니터 앞에서는 브라우저가 마지막 3D 프레임을 유지한다.
    // 입력 처리는 즉시 하고, 보조 화면 갱신은 스크롤이 잠깐 멎은 뒤에만 한다.
    const reading = ui.zoom && hd.on && !viewDirty && !leaving && !fadeTo;
    if (reading) {
      checkPointer(false); flushMain();
      const next = Math.max(lastInput + 180, sideDirty ? 0 : termTimer);
      if (now < next) {
        timer = setTimeout(wake, next - now);
        return;
      }
    }
    const zt = ui.zoom ? 1 : 0;
    const orbMoving = Math.abs(og.yaw - orb.yaw) > 1e-4 || Math.abs(og.el - orb.el) > 1e-4 || Math.abs(og.zoom - orb.zoom) > 1e-4;
    const coast = !drag && !pinch && !ui.zoom && (Math.abs(og.vyaw) > 1e-3 || Math.abs(og.vel) > 1e-3);
    const still = !reduce && !drag && !ui.zoom && now - lastInput > 1500;
    // 카메라가 멈춰 있을 때 마우스만 움직여도 전체 장면을 다시 그리던 비용을 없앤다.
    if (!ui.zoom && zm === 0 && !orbMoving && !coast && !still && swayAmp < .001 &&
        !viewDirty && !mainDirty && !sideDirty && !fadeTo && now < nextLED && now < termTimer) {
      checkPointer(false);
      if (!raf) timer = setTimeout(wake, Math.min(nextLED, termTimer) - now);
      return;
    }
    // 가만히 있으면(4초) 30fps로 쉰다
    const idle = now - lastInput > 4000 && !drag && !fadeTo && zm === zt && !orbMoving;
    // 주사율이 높은 화면에서도 유휴 렌더링은 초당 30장으로 제한한다.
    const dtMs = now - last;
    if (idle && dtMs < 1000 / 30 - .5) { wake(); return; }
    const dt = clamp(dtMs / 1000, 0, .05);
    last = now;
    if (!idle && !ui.zoom && (orbMoving || coast || zm > 0)) adapt(now, dtMs);
    // 손을 뗀 뒤 살짝 미끄러지는 관성
    if (coast) {
      og.yaw += og.vyaw * dt; og.el += og.vel * dt; clampOrbit();
      const f = Math.exp(-dt * 5); og.vyaw *= f; og.vel *= f;
    }
    // 트랙패드·드래그는 입력을 그대로 따르고, 단발 휠은 짧게 보간한다.
    const kO = reduce || drag || pinch || directWheel ? 1 : 1 - Math.exp(-dt * 55);
    directWheel = false;
    orb.yaw += (og.yaw - orb.yaw) * kO; orb.el += (og.el - orb.el) * kO; orb.zoom += (og.zoom - orb.zoom) * kO;
    if (!orbMoving) { orb.yaw = og.yaw; orb.el = og.el; orb.zoom = og.zoom; }
    if (zm !== zt) zm = reduce ? zt : clamp(zm + (zt - zm > 0 ? dt / .42 : -dt / .34), 0, 1);
    if (leaving && ui.zoom) push = Math.min(1, push + dt / .32);
    // 손대지 않으면 상자가 아주 천천히 좌우로 흔들린다 (유리에 비친 빛이 움직인다)
    swayAmp += ((still ? 1 : 0) - swayAmp) * (1 - Math.exp(-dt * 1.5));
    const e = placeCamera(now);
    updateHD();
    // 마우스가 움직였거나 카메라가 움직이는 동안에만 무엇을 가리키는지 다시 본다 (키보드로 고른 줄을 마우스 위치가 덮어쓰지 않게)
    checkPointer(orbMoving || zm !== zt);
    flushMain();
    viewDirty = false;
    if (now >= nextLED) {
      nextLED = now + 70;
      const a = ledCol.array;
      ledBase.forEach((c, i) => {
        const on = Math.random() < (i === (ui.zoom ? LEDS.length - 1 - (ui.cursor % LEDS.length) : -1) ? .45 : .82) ? 1 : .12;
        a[i * 3] = c[0] * on; a[i * 3 + 1] = c[1] * on; a[i * 3 + 2] = c[2] * on;
      });
      ledCol.needsUpdate = true;
    }
    if ((!orbMoving && zm === zt && !drag && !pinch) || reading) {
      tickTerm(now);
      if (sideDirty) { sideDirty = false; drawSide(); }
    }
    if (fadeTo) { const t = Math.min(1, (now - fadeTo.t0) / fadeTo.dur); finalMat.uniforms.fade.value = fadeTo.from + (fadeTo.to - fadeTo.from) * t * t; if (t >= 1) { const f = fadeTo; fadeTo = null; f.then(); } }
    // 모니터로 다가가면 의자와 유리가 사라진다 (휴대폰 세로 화면에서는 카메라가 의자 뒤에 선다)
    if (chairMat) { const o = 1 - clamp((e - .08) / .35, 0, 1); chair.visible = o > .01; if (chairMat.transparent !== (o < 1)) { chairMat.transparent = o < 1; chairMat.needsUpdate = true; } chairMat.opacity = o; }
    glassMat.uniforms.k.value = 1 - clamp(e * 1.6, 0, 1); glass.visible = e < .62;
    const tilt = (reduce ? .6 : .85) * (1 - e); finalMat.uniforms.tilt.value = tilt;
    // 1) 장면  2) 밝은 곳 번짐  3) 위아래 흐림용 반 해상도 판  4) 합성
    renderer.setRenderTarget(rtScene); renderer.render(scene, camera);
    // 각 후처리 판은 윗단의 결과로 덮어쓰므로 미리 지울 필요가 없다.
    renderer.autoClear = false;
    brightMat.uniforms.t.value = rtScene.texture; brightMat.uniforms.texel.value.set(1 / rtScene.width, 1 / rtScene.height); pass(brightMat, rtA);
    blurMat.uniforms.t.value = rtA.texture; blurMat.uniforms.dir.value.set(1 / rtA.width, 0); pass(blurMat, rtB);
    blurMat.uniforms.t.value = rtB.texture; blurMat.uniforms.dir.value.set(0, 1 / rtA.height); pass(blurMat, rtA);
    downsample(rtA, rtC);
    blurMat.uniforms.t.value = rtC.texture; blurMat.uniforms.dir.value.set(1.5 / rtC.width, 0); pass(blurMat, rtD);
    blurMat.uniforms.t.value = rtD.texture; blurMat.uniforms.dir.value.set(0, 1.5 / rtC.height); pass(blurMat, rtC);
    if (tilt > .002) {
      downsample(rtScene, rtS);
      blurMat.uniforms.t.value = rtS.texture; blurMat.uniforms.dir.value.set((SMALL ? .8 : 1.6) / rtS.width, 0); pass(blurMat, rtT);
      blurMat.uniforms.t.value = rtT.texture; blurMat.uniforms.dir.value.set(0, (SMALL ? .8 : 1.6) / rtS.height); pass(blurMat, rtS);
    }
    finalMat.uniforms.time.value = reduce ? 0 : now / 1000; pass(finalMat, null);
    renderer.autoClear = true;
    if (hd.on && !raf) timer = setTimeout(wake, Math.max(0, termTimer - now));
    else wake();
  }
  const api = {
    pause() { running = false; clearTimeout(timer); timer = 0; if (raf) cancelAnimationFrame(raf); raf = 0; if (hd.on) hideHD(); },
    resume() { if (running) return; running = true; last = performance.now(); lastInput = last; pendingResize = true; wake(); },
    // 확인용
    renderer, camera, ui, zoomIn, zoomOut, setCursor, orbit: og, home: CAM,
    setOrbit(yaw = CAM.yaw, el = CAM.el, zoom = 1) { og.yaw = yaw; og.el = el; og.zoom = zoom; clampOrbit(); Object.assign(orb, { yaw: og.yaw, el: og.el, zoom: og.zoom }); viewDirty = true; wake(); },
    get pr() { return pr; }
  };
  window.__room = api;
  api.resume();
  hitchUntil = last + 2000;
  return api;
}
