// egowa — 원룸 창가 홈랩 책상. Blender에서 구운 방을 불러오고, 화면·LED·빗방울만 실시간으로 그린다.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

const $ = q => document.querySelector(q);
const root = document.documentElement;
const ASSETS = root.dataset.assets || 'assets/';
const posts = JSON.parse($('#posts-data').textContent);
const BASE = root.dataset.base || 'https://egowa.github.io/posts/';
const href = p => p.u || BASE + encodeURIComponent(p.s) + '/';
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

function webglOK() { try { const c = document.createElement('canvas'); return !!c.getContext('webgl2'); } catch (e) { return false; } }
function goStatic(reason) { root.classList.add('static'); root.classList.remove('loading'); if (reason) console.info('static:', reason); }
if (!webglOK() || location.hash === '#list') goStatic('no webgl or #list');
else boot().catch(e => { console.error(e); goStatic('error'); });

async function boot() {
  root.classList.add('loading');
  const bar = $('#load i');
  const meta = await (await fetch(ASSETS + 'scene.json')).json();

  /* ───────── 렌더러, 장면 ───────── */
  const canvas = $('#room');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#05060c');
  const camera = new THREE.PerspectiveCamera(meta.camera.vfov, meta.camera.aspect, .02, 200);

  /* ───────── 불러오기 (진행률 표시) ───────── */
  const manager = new THREE.LoadingManager();
  manager.onProgress = (_, done, total) => { bar.style.width = `${Math.round(done / total * 100)}%`; };
  const tl = new THREE.TextureLoader(manager);
  const loadTex = (name, flip = false) => new Promise((res, rej) => tl.load(ASSETS + name, t => { t.flipY = flip; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); res(t); }, undefined, rej));
  const [gltf, tShell, tDesk, tRack, tCity, tDrops] = await Promise.all([
    new GLTFLoader(manager).loadAsync(ASSETS + 'room.glb'),
    loadTex('bake_shell.webp'), loadTex('bake_desk.webp'), loadTex('bake_rack.webp'), loadTex('city.jpg', true), loadTex('drops.png', true)
  ]);
  tDrops.colorSpace = THREE.NoColorSpace; tDrops.wrapS = tDrops.wrapT = THREE.RepeatWrapping;
  const baked = { baked_shell: tShell, baked_desk: tDesk, baked_rack: tRack };
  gltf.scene.traverse(o => {
    if (!o.isMesh) return;
    const key = Object.keys(baked).find(k => o.name.startsWith(k) || (o.parent && o.parent.name.startsWith(k)));
    o.material = new THREE.MeshBasicMaterial({ map: baked[key] || null, color: baked[key] ? 0xffffff : 0x111111 });
  });
  scene.add(gltf.scene);

  /* ───────── 네 귀퉁이로 사각형 만들기 ───────── */
  function quad(c, mat, uv = [[0, 0], [1, 0], [1, 1], [0, 1]]) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([...c[0], ...c[1], ...c[2], ...c[0], ...c[2], ...c[3]], 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute([...uv[0], ...uv[1], ...uv[2], ...uv[0], ...uv[2], ...uv[3]], 2));
    g.computeVertexNormals();
    const m = new THREE.Mesh(g, mat); scene.add(m); return m;
  }
  const V = a => new THREE.Vector3(...a);

  // 창밖 도시
  quad(meta.city, new THREE.MeshBasicMaterial({ map: tCity, color: new THREE.Color(1.0, 1.0, 1.0) }));

  /* ───────── 모니터 화면 (캔버스) ───────── */
  const scr = {
    main: makeScreen(meta.mon_main_screen, 1600, 900),
    side: makeScreen(meta.mon_side_screen, 720, 1280)
  };
  function makeScreen(c, w, h) {
    const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
    const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
    const mesh = quad(c, new THREE.MeshBasicMaterial({ map: t }));
    mesh.position.add(new THREE.Vector3().subVectors(V(c[0]), V(c[1])).cross(new THREE.Vector3().subVectors(V(c[3]), V(c[0]))).normalize().multiplyScalar(-.0006));
    return { cv, x: cv.getContext('2d'), t, mesh, w, h, corners: c };
  }

  /* ───────── 빗방울 유리 (화면 공간 굴절) ───────── */
  const rt = new THREE.WebGLRenderTarget(4, 4, { colorSpace: THREE.SRGBColorSpace, samples: 0 });
  const glassMat = new THREE.ShaderMaterial({
    uniforms: { tScene: { value: rt.texture }, tDrops: { value: tDrops }, res: { value: new THREE.Vector2(1, 1) }, time: { value: 0 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform sampler2D tScene; uniform sampler2D tDrops; uniform vec2 res; uniform float time; varying vec2 vUv;
      vec3 S(vec2 u){ return texture2D(tScene, clamp(u, .001, .999)).rgb; }
      void main(){
        vec2 suv = gl_FragCoord.xy / res, px = 1. / res;
        vec2 p = vUv * vec2(1.15, 1.35);
        // 붙어 있는 물방울
        vec4 a = texture2D(tDrops, p);
        // 천천히 미끄러지는 큰 물방울 (같은 그림을 다른 크기로, 굵은 방울만)
        vec4 b = texture2D(tDrops, p * vec2(.72, .62) + vec2(.37, time * .011));
        float wb = smoothstep(.6, .85, b.b) * b.a;
        vec2 n = (a.rg * 2. - 1.) * a.a;
        n = mix(n, b.rg * 2. - 1., wb);
        float h = max(a.b, b.b * wb), wet = max(a.a, wb);
        // 젖은 유리 너머: 살짝 번진 도시
        vec3 base = S(suv) * .36 + (S(suv + vec2(px.x, px.y) * 1.6) + S(suv - vec2(px.x, px.y) * 1.6) + S(suv + vec2(px.x, -px.y) * 1.6) + S(suv + vec2(-px.x, px.y) * 1.6)) * .16;
        // 물방울은 작은 렌즈: 뒤의 풍경을 끌어와 비친다
        vec3 drop = S(suv - n * vec2(res.y / res.x, 1.) * .028);
        vec3 c = mix(base, drop, smoothstep(.05, .5, wet));
        float rim = smoothstep(.45, .95, length(n)) * wet;
        c *= 1. + h * .18 - rim * .45;
        // 책상 스탠드가 물방울 위에 맺히는 작은 빛
        float sp = pow(max(dot(n, normalize(vec2(-.5, .6))), 0.), 7.) * wet;
        c += vec3(1., .82, .58) * sp * .32;
        c = mix(c, c * vec3(.93, .97, 1.05), .35);
        gl_FragColor = vec4(c, 1.);
        #include <colorspace_fragment>
      }`
  });
  const glass = [quad(meta.glass_l, glassMat), quad(meta.glass_r, glassMat)];
  glass.forEach(g => g.renderOrder = 10);

  /* ───────── 마무리: 밝은 곳만 살짝 번지게, 가장자리는 어둡게, 아주 옅은 필름 입자 ───────── */
  const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }));
  composer.addPass(new RenderPass(scene, camera));
  const bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), .3, .5, .9);
  composer.addPass(bloom);
  const grade = new ShaderPass({
    uniforms: { tDiffuse: { value: null }, time: { value: 0 }, aspect: { value: 1 } },
    vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform sampler2D tDiffuse; uniform float time, aspect; varying vec2 vUv;
      float rnd(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
      void main(){
        vec3 c = texture2D(tDiffuse, vUv).rgb;
        vec2 q = (vUv - .5) * vec2(aspect, 1.);
        c *= mix(1., smoothstep(1.25, .25, length(q)), .55);
        c += (rnd(vUv * 1000. + fract(time) * 37.) - .5) * .008;
        gl_FragColor = vec4(c, 1.);
      }`
  });
  composer.addPass(grade);
  composer.addPass(new OutputPass());

  /* ───────── 스위치 LED (깜빡임) ───────── */
  const ledTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(.2, 'rgba(255,255,255,.8)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
  const leds = meta.switch_leds.map((p, i) => {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: ledTex, color: i < 15 ? 0x6dff8e : 0xffbe4a, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    s.position.copy(V(p)).add(new THREE.Vector3(0, 0, .004)); s.scale.setScalar(.012); scene.add(s); return s;
  });

  /* ───────── 패치 포트 = 글 ───────── */
  const ringTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const x = c.getContext('2d'); x.strokeStyle = '#fff'; x.lineWidth = 10; x.shadowColor = '#fff'; x.shadowBlur = 16; x.strokeRect(24, 30, 80, 68); return new THREE.CanvasTexture(c); })();
  const hitGeo = new THREE.BoxGeometry(.016, .03, .004);
  const ports = meta.ports.slice(0, posts.length).map((p, i) => {
    const m = new THREE.Mesh(hitGeo, new THREE.MeshBasicMaterial({ visible: false }));
    m.position.copy(V(p)); m.userData.i = i; scene.add(m);
    const ring = new THREE.Sprite(new THREE.SpriteMaterial({ map: ringTex, color: 0x8fb0ff, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false }));
    ring.position.copy(V(p)).add(new THREE.Vector3(0, 0, .006)); ring.scale.setScalar(.03); scene.add(ring); m.userData.ring = ring;
    return m;
  });

  /* ───────── 화면 그리기 ───────── */
  await Promise.race([document.fonts.load('600 40px "Pretendard Variable"'), new Promise(r => setTimeout(r, 2000))]);
  const SANS = '"Pretendard Variable", Pretendard, sans-serif', MONO = '"JetBrains Mono", ui-monospace, monospace';
  let hover = -1, selected = -1;
  function drawMain() {
    const { x, w, h } = scr.main;
    const g = x.createLinearGradient(0, 0, 0, h); g.addColorStop(0, '#151827'); g.addColorStop(1, '#232338'); x.fillStyle = g; x.fillRect(0, 0, w, h);
    x.fillStyle = '#0e0f13'; x.fillRect(0, 0, w, 30);
    x.font = `500 15px ${MONO}`; x.fillStyle = '#8c96aa'; x.fillText('1  2  3', 16, 20);
    const now = new Date(); x.textAlign = 'right'; x.fillText(`${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`, w - 16, 20); x.textAlign = 'left';
    // 브라우저 창
    const bx = 40, by = 56, bw = w - 80, bh = h - 96;
    x.fillStyle = '#131416'; roundRect(x, bx, by, bw, bh, 10); x.fill();
    x.strokeStyle = '#7aa2ff'; x.lineWidth = 2; roundRect(x, bx, by, bw, bh, 10); x.stroke();
    x.fillStyle = '#1c1d21'; x.fillRect(bx + 2, by + 2, bw - 4, 40);
    x.fillStyle = '#2a2c31'; roundRect(x, bx + 90, by + 10, bw - 180, 22, 11); x.fill();
    x.fillStyle = '#9a9ca2'; x.font = `500 14px ${SANS}`; x.fillText(selected >= 0 ? `egowa.github.io/posts/${posts[selected].s}/` : 'egowa.github.io', bx + 106, by + 26);
    const cx = bx + 140, cw = bw - 280;
    if (selected < 0) {
      x.fillStyle = '#e9e9ea'; x.font = `700 40px ${SANS}`; x.fillText('안녕하세요, egowa예요.', cx, by + 130);
      x.fillStyle = '#9a9ca2'; x.font = `400 19px ${SANS}`; x.fillText('집에 작은 서버를 두고 네트워크와 리눅스를 만지면서 겪은 일을 적습니다.', cx, by + 172);
      x.fillStyle = '#e9e9ea'; x.font = `700 19px ${SANS}`; x.fillText('글', cx, by + 236); x.fillRect(cx, by + 244, 20, 2);
      posts.slice(0, 12).forEach((p, i) => {
        const y = by + 284 + i * 41;
        if (i === hover) { x.fillStyle = 'rgba(122,162,255,.14)'; x.fillRect(cx - 12, y - 27, cw + 24, 38); }
        x.fillStyle = '#6f7176'; x.font = `500 15px ${SANS}`; x.fillText(String(posts.length - i), cx, y);
        x.fillStyle = i === hover ? '#ffffff' : '#d6d6d9'; x.font = `500 19px ${SANS}`; x.fillText(clip(x, p.t, cw - 170), cx + 44, y);
        x.fillStyle = '#6f7176'; x.font = `400 15px ${SANS}`; x.textAlign = 'right'; x.fillText(p.d.replace(/\./g, '. ') + '.', cx + cw, y); x.textAlign = 'left';
      });
    } else {
      const p = posts[selected];
      const L = bx + 110, LW = bw - 220;
      x.fillStyle = '#7aa2ff'; x.font = `600 22px ${SANS}`; x.fillText(`No.${posts.length - selected}   ${p.d.replace(/\./g, '. ')}.   ${p.m}분`, L, by + 116);
      x.fillStyle = '#f4f4f5'; x.font = `700 60px ${SANS}`;
      const lines = wrap(x, p.t, LW).slice(0, 2); lines.forEach((l, i) => x.fillText(l, L, by + 190 + i * 74));
      let y = by + 190 + (lines.length - 1) * 74 + 36;
      x.font = `500 18px ${SANS}`; let tx = L;
      p.g.forEach(t => { const tw = x.measureText(t).width + 26; x.fillStyle = '#24262c'; roundRect(x, tx, y, tw, 34, 17); x.fill(); x.fillStyle = '#b9bbc1'; x.fillText(t, tx + 13, y + 23); tx += tw + 8; });
      y += 34 + 52;
      x.fillStyle = '#c5c7cc'; x.font = `400 28px ${SANS}`;
      const body = wrap(x, p.x, LW), max = Math.max(2, Math.floor((by + bh - 120 - y) / 46));
      const shown = body.slice(0, max); shown.forEach((l, i) => x.fillText(i === max - 1 && body.length > max ? l.replace(/[.,]?$/, ' …') : l, L, y + 28 + i * 46));
      const yb = Math.min(y + shown.length * 46 + 44, by + bh - 96);
      x.fillStyle = '#7aa2ff'; roundRect(x, L, yb, 190, 60, 30); x.fill();
      x.fillStyle = '#0d1020'; x.font = `700 24px ${SANS}`; x.fillText('글 읽기  ↵', L + 36, yb + 39);
    }
    scr.main.t.needsUpdate = true;
  }
  const term = ['egowa@arch ~ $ journalctl -fu adguardhome'];
  for (let i = 0; i < 26; i++) term.push(`02:${String(10 + (i >> 2)).padStart(2, '0')}:${String((i * 7) % 60).padStart(2, '0')} query ${['github.com', 'nixos.org', 'tailscale.com', 'jellyfin.home', 'cache.nixos.org', 'archlinux.org'][i % 6]} A`);
  const domains = ['github.com', 'nixos.org', 'tailscale.com', 'jellyfin.home', 'cache.nixos.org', 'archlinux.org', 'hub.docker.com', 'gohugo.io'];
  function drawSide() {
    const { x, w, h } = scr.side;
    x.fillStyle = '#0e0f13'; x.fillRect(0, 0, w, h);
    x.strokeStyle = '#7aa2ff'; x.lineWidth = 2; roundRect(x, 12, 40, w - 24, h - 60, 10); x.stroke();
    x.font = `500 19px ${MONO}`;
    const lh = 29, max = Math.floor((h - 100) / lh);
    term.slice(-max).forEach((l, i) => {
      x.fillStyle = l.startsWith('egowa@') ? '#7aa2ff' : l.includes('cat ') ? '#e9e9ea' : l.includes('BLOCK') ? '#ff8f8f' : '#9aa1ae';
      x.fillText(l.slice(0, 52), 30, 80 + i * lh);
    });
    scr.side.t.needsUpdate = true;
  }
  let termTimer = 0;
  function tickTerm(dt) {
    termTimer -= dt; if (termTimer > 0) return; termTimer = .6 + Math.random() * 1.6;
    const t = new Date(); const ts = `${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}:${String(t.getSeconds()).padStart(2, '0')}`;
    const d = domains[Math.random() * domains.length | 0];
    term.push(Math.random() < .08 ? `${ts} BLOCK ads.example.net` : `${ts} query ${d} A`); drawSide();
  }
  function roundRect(x, a, b, w, h, r) { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); }
  function clip(x, s, w) { if (x.measureText(s).width <= w) return s; while (s.length && x.measureText(s + '…').width > w) s = s.slice(0, -1); return s + '…'; }
  function wrap(x, s, w) { const out = []; let line = ''; for (const word of s.split(' ')) { const t = line ? line + ' ' + word : word; if (x.measureText(t).width > w && line) { out.push(line); line = word; } else line = t; } if (line) out.push(line); return out; }
  drawMain(); drawSide();

  /* ───────── 카메라 ───────── */
  const home = { pos: V(meta.camera.pos), target: V(meta.camera.target) };
  const mc = meta.mon_main_screen.map(V);
  const mCenter = mc[0].clone().add(mc[2]).multiplyScalar(.5);
  const mNormal = new THREE.Vector3().subVectors(mc[1], mc[0]).cross(new THREE.Vector3().subVectors(mc[3], mc[0])).normalize();
  const mWidth = mc[0].distanceTo(mc[1]);
  // 모니터 앞: 화면 폭이 뷰포트에 들어오도록 거리를 잡는다 (세로 화면에서는 더 멀리)
  const monitorView = { pos: new THREE.Vector3(), target: mCenter.clone() };
  function fitMonitor() {
    const hf = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) * camera.aspect);
    const d = Math.max(.52, mWidth / 2 * 1.06 / Math.tan(hf / 2));
    monitorView.pos.copy(mCenter).add(mNormal.clone().multiplyScalar(d)).add(new THREE.Vector3(0, .02, 0));
    if (selected >= 0) goal.pos.copy(monitorView.pos);
  }
  const cur = { pos: home.pos.clone(), target: home.target.clone() }, goal = { pos: home.pos.clone(), target: home.target.clone() };
  let portrait = false, wasPortrait = false, pan = 0, panGoal = 0;
  function resize() {
    const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false);
    camera.aspect = w / h; portrait = camera.aspect < 1.15;
    // 가로가 좁으면 세로 화각을 넓히되, 세로 화면에서는 좌우로 끌어서 둘러본다
    const hf = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(meta.camera.vfov) / 2) * meta.camera.aspect);
    camera.fov = portrait ? 64 : Math.max(meta.camera.vfov, THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(hf / 2) / camera.aspect)) * .96);
    camera.updateProjectionMatrix();
    if (portrait && !wasPortrait) pan = panGoal = .62; wasPortrait = portrait;
    fitMonitor();
    const pr = renderer.getPixelRatio(); rt.setSize(Math.round(w * pr), Math.round(h * pr)); glassMat.uniforms.res.value.set(w * pr, h * pr);
    composer.setPixelRatio(pr); composer.setSize(w, h); grade.uniforms.aspect.value = w / h;
  }
  addEventListener('resize', resize); resize();

  /* ───────── 상호작용 ───────── */
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(9, 9);
  let look = { x: 0, y: 0 }, lookGoal = { x: 0, y: 0 }, drag = null;
  canvas.addEventListener('pointermove', e => {
    ndc.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    if (!portrait && hover < 0) { lookGoal.x = ndc.x; lookGoal.y = ndc.y; }
    if (drag && portrait) { panGoal = THREE.MathUtils.clamp(drag.pan + (e.clientX - drag.x) / innerWidth * -1.6, -.55, .75); }
    $('#tip').style.transform = `translate(${e.clientX + 16}px, ${e.clientY + 18}px)`;
  });
  canvas.addEventListener('pointerdown', e => { touchy = e.pointerType !== 'mouse'; drag = { x: e.clientX, pan: panGoal, t: performance.now() }; });
  canvas.addEventListener('pointerup', e => {
    const moved = drag && Math.abs(e.clientX - drag.x) > 8; drag = null; if (moved) return;
    ndc.set(e.clientX / innerWidth * 2 - 1, -(e.clientY / innerHeight) * 2 + 1);
    const i = pickPort(); if (i >= 0) select(i); else if (selected >= 0 && !hitMonitor()) select(-1);
    else if (selected >= 0 && hitMonitor()) openPost();
  });
  canvas.addEventListener('pointerleave', () => { ndc.set(9, 9); lookGoal.x = lookGoal.y = 0; setHover(-1); });
  // 포트는 화면에서 아주 작으므로, 커서에서 가장 가까운 포트를 고른다 (터치는 더 넓게)
  let touchy = matchMedia('(pointer: coarse)').matches;
  const pv = new THREE.Vector3();
  function pickPort() {
    if (ndc.x > 2) return -1;
    const R = touchy ? 30 : 15, sx = (ndc.x + 1) / 2 * innerWidth, sy = (1 - ndc.y) / 2 * innerHeight;
    let best = -1, bd = R * R;
    ports.forEach((m, i) => { pv.copy(m.position).project(camera); if (pv.z > 1) return; const dx = (pv.x + 1) / 2 * innerWidth - sx, dy = (1 - pv.y) / 2 * innerHeight - sy, d = dx * dx + dy * dy * 1.6; if (d < bd) { bd = d; best = i; } });
    return best;
  }
  function hitMonitor() { ray.setFromCamera(ndc, camera); return ray.intersectObject(scr.main.mesh, false).length > 0; }
  function setHover(i) {
    if (i === hover) return; hover = i; canvas.style.cursor = i >= 0 ? 'pointer' : '';
    const tip = $('#tip'); tip.hidden = i < 0;
    if (i >= 0) { tip.querySelector('b').textContent = `No.${posts.length - i}`; tip.querySelector('span').textContent = posts[i].t; }
    if (selected < 0) drawMain();
  }
  function select(i) {
    selected = i; drawMain();
    const p = posts[i];
    if (i >= 0) {
      Object.assign(goal, { pos: monitorView.pos.clone(), target: monitorView.target.clone() });
      term.push(`egowa@arch ~ $ cat posts/${String(posts.length - i).padStart(2, '0')}.md`, `# ${p.t}`); drawSide();
      root.classList.add('reading');
      $('#post-k').textContent = `No.${posts.length - i} · ${p.d.replace(/\./g, '. ')}.`; $('#post-t').textContent = p.t;
      $('#post-a').href = href(p);
    } else { Object.assign(goal, { pos: home.pos.clone(), target: home.target.clone() }); root.classList.remove('reading'); }
  }
  function openPost() { if (selected >= 0) location.href = href(posts[selected]); }
  $('#post-back').addEventListener('click', () => select(-1));
  $('#post-prev').addEventListener('click', () => select((selected - 1 + posts.length) % posts.length));
  $('#post-next').addEventListener('click', () => select((selected + 1) % posts.length));
  addEventListener('keydown', e => {
    if (e.key === 'Escape' && selected >= 0) select(-1);
    else if (e.key === 'Enter' && selected >= 0 && document.activeElement === document.body) openPost();
    else if ((e.key === 'ArrowRight' || e.key === 'ArrowDown') && selected >= 0) select((selected + 1) % posts.length);
    else if ((e.key === 'ArrowLeft' || e.key === 'ArrowUp') && selected >= 0) select((selected - 1 + posts.length) % posts.length);
  });
  // 키보드·화면낭독기용 숨은 목록: 초점을 받으면 그 포트를 고른다
  document.querySelectorAll('#index a[data-i]').forEach(a => a.addEventListener('focus', () => select(+a.dataset.i)));

  /* ───────── 루프 ───────── */
  root.classList.remove('loading'); root.classList.add('ready');
  let last = performance.now(), ledT = 0;
  const tmpT = new THREE.Vector3();
  function frame(now) {
    const dt = Math.min(.05, (now - last) / 1000); last = now;
    const k = 1 - Math.exp(-dt * (reduce ? 20 : 3.2));
    cur.pos.lerp(goal.pos, k); cur.target.lerp(goal.target, k);
    look.x += (lookGoal.x - look.x) * (1 - Math.exp(-dt * 2.5)); look.y += (lookGoal.y - look.y) * (1 - Math.exp(-dt * 2.5));
    pan += (panGoal - pan) * (1 - Math.exp(-dt * 6));
    const sway = selected < 0 ? 1 : .25;
    camera.position.copy(cur.pos).add(new THREE.Vector3(look.x * .06 * sway, look.y * .03 * sway, 0));
    tmpT.copy(cur.target).add(new THREE.Vector3(look.x * .05 * sway + (portrait && selected < 0 ? pan : 0), look.y * .03 * sway, 0));
    camera.lookAt(tmpT);
    // 포트 위 마우스
    if (ndc.x < 2) setHover(pickPort());
    ports.forEach((p, i) => { const r = p.userData.ring.material; const want = i === hover ? .9 : i === selected ? .6 : 0; r.opacity += (want - r.opacity) * .2; });
    ledT -= dt; if (ledT < 0) { ledT = .06; leds.forEach((l, i) => { l.material.opacity = Math.random() < (i === selected ? .5 : .82) ? 1 : .15; }); }
    tickTerm(dt);
    glassMat.uniforms.time.value = now / 1000;
    // 1) 유리 없이 장면을 그려 두고 2) 유리가 그 장면을 굴절해 비춘다
    glass.forEach(g => g.visible = false); renderer.setRenderTarget(rt); renderer.render(scene, camera);
    glass.forEach(g => g.visible = true); renderer.setRenderTarget(null);
    grade.uniforms.time.value = reduce ? 0 : now / 1000; composer.render(dt);
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
  window.__room = { select, camera, meta, pick: (x, y) => { ndc.set(x / innerWidth * 2 - 1, -(y / innerHeight) * 2 + 1); return pickPort(); } };
}
