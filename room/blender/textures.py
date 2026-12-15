# 방에 쓰는 이미지 텍스처를 만든다: 모니터 화면, 랙 장비 앞면, 화이트보드, 포스트잇, 작은 포스터, 걸이판 앞면.
# 실행: python textures.py
# 글꼴은 아래 FONT_DIRS에서 찾는다 (Windows 글꼴 폴더, 리눅스 /usr/share/fonts, 이 폴더의 fonts/). 없으면 PIL 기본 글꼴.
import os as _os, sys, re, glob, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
HERE = _os.path.dirname(_os.path.abspath(__file__)) + '/'
T = HERE + 'tex/'
_os.makedirs(T, exist_ok=True)
rnd = random.Random(7)

FONT_DIRS = [HERE + 'fonts', 'C:/Windows/Fonts', _os.path.expanduser('~/AppData/Local/Microsoft/Windows/Fonts'), '/usr/share/fonts', '/usr/local/share/fonts', _os.path.expanduser('~/.fonts')]
_cache = {}
def font(cands, size):
    """후보 파일 이름(대소문자 무시) 중 처음 찾은 글꼴."""
    key = (tuple(cands), size)
    if key in _cache: return _cache[key]
    for c in cands:
        for d in FONT_DIRS:
            for p in glob.glob(d + '/**/*', recursive=True) if d.startswith('/usr') else glob.glob(d + '/*'):
                if _os.path.basename(p).lower() == c.lower():
                    _cache[key] = ImageFont.truetype(p, size); return _cache[key]
    _cache[key] = ImageFont.load_default(size); return _cache[key]
MONO = lambda s, b=False: font(['JetBrainsMonoNerdFont-Bold.ttf' if b else 'JetBrainsMonoNerdFont-Regular.ttf', 'JetBrainsMono-Bold.ttf' if b else 'JetBrainsMono-Regular.ttf', 'consolab.ttf' if b else 'consola.ttf', 'DejaVuSansMono-Bold.ttf' if b else 'DejaVuSansMono.ttf'], s)
SANS_KO = lambda s, b=False: font(['Pretendard-SemiBold.otf' if b else 'Pretendard-Medium.otf', 'malgunbd.ttf' if b else 'malgun.ttf', 'NotoSansCJK-Bold.ttc' if b else 'NotoSansCJK-Regular.ttc'], s)
SERIF_I = lambda s: font(['georgiai.ttf', 'GARAIT.TTF', 'timesi.ttf', 'DejaVuSerif-Italic.ttf'], s)
SERIF = lambda s: font(['GARA.TTF', 'georgia.ttf', 'times.ttf', 'DejaVuSerif.ttf'], s)
HAND = lambda s: font(['Inkfree.ttf', 'segoepr.ttf', 'DejaVuSans.ttf'], s)

def posts():
    """글 제목·날짜를 content/posts 에서 읽는다 (최신 먼저)."""
    out = []
    for p in glob.glob(HERE + '../../content/posts/*/index.md'):
        t = open(p, encoding='utf-8').read()
        m = re.search(r'^title\s*[:=]\s*["\']?(.+?)["\']?\s*$', t, re.M); d = re.search(r'^date\s*[:=]\s*["\']?(\d{4}-\d{2}-\d{2})', t, re.M)
        if m and d and not re.search(r'^draft\s*[:=]\s*true', t, re.M): out.append((d.group(1), m.group(1)))
    return sorted(out, reverse=True)

# ── 가운데 모니터: 블로그 글 목록 (웹에서는 실시간 캔버스가 덮는다. 렌더·굽기용) ──
def main_screen():
    W, H = 2560, 1440
    im = Image.new('RGB', (W, H), (18, 20, 30)); d = ImageDraw.Draw(im)
    for y in range(H): d.line([(0, y), (W, y)], fill=(int(20 + 14 * y / H), int(24 + 10 * y / H), int(38 + 20 * y / H)))
    d.rectangle([0, 0, W, 48], fill=(13, 14, 18)); d.text((30, 24), '1  2  3', font=MONO(24), fill=(122, 162, 255), anchor='lm')
    d.text((W - 30, 24), '02:14', font=MONO(24), fill=(166, 173, 189), anchor='rm')
    bx, by, bw, bh = 54, 80, W - 108, H - 120
    d.rounded_rectangle([bx, by, bx + bw, by + bh], 16, fill=(18, 19, 22), outline=(122, 162, 255), width=3)
    d.rectangle([bx + 2, by + 2, bx + bw - 2, by + 70], fill=(26, 27, 31))
    d.rounded_rectangle([bx + 150, by + 16, bx + bw - 150, by + 56], 20, fill=(38, 40, 45)); d.text((bx + 180, by + 36), 'egowa.github.io/posts/', font=SANS_KO(22), fill=(154, 156, 162), anchor='lm')
    lx = bx + 90; y = by + 160
    d.text((lx, y), '글', font=SANS_KO(46, True), fill=(236, 236, 238)); d.text((lx + 70, y + 12), f'{len(posts())}편 · 최신 글이 위', font=SANS_KO(26), fill=(125, 128, 136))
    y += 110
    for i, (dt, t) in enumerate(posts()[:12]):
        if i == 0: d.rounded_rectangle([lx - 24, y - 12, lx + 1270, y + 58], 12, fill=(38, 42, 56))
        d.text((lx + 30, y + 22), f'{len(posts()) - i:02d}', font=MONO(24), fill=(159, 184, 255) if i == 0 else (98, 101, 108), anchor='rm')
        d.text((lx + 70, y + 22), t[:44], font=SANS_KO(32, i == 0), fill=(255, 255, 255) if i == 0 else (207, 208, 212), anchor='lm')
        d.text((lx + 1250, y + 22), dt.replace('-', '. ') + '.', font=SANS_KO(24), fill=(111, 113, 120), anchor='rm')
        y += 80
    px = lx + 1400
    d.line([(px - 60, by + 140), (px - 60, by + bh - 140)], fill=(38, 40, 46), width=2)
    if posts():
        d.text((px, by + 170), f'No.{len(posts())}  ·  {posts()[0][0]}', font=SANS_KO(26, True), fill=(122, 162, 255))
        d.text((px, by + 230), posts()[0][1][:18], font=SANS_KO(52, True), fill=(244, 244, 245))
        for k in range(8): d.rectangle([px, by + 360 + k * 48, px + rnd.randint(600, 900), by + 380 + k * 48], fill=(70, 72, 78))
        d.rounded_rectangle([px, by + bh - 240, px + 260, by + bh - 164], 38, fill=(122, 162, 255)); d.text((px + 130, by + bh - 202), '글 읽기  ↵', font=SANS_KO(30, True), fill=(13, 16, 32), anchor='mm')
    im.save(T + 'screen_main.png')

# ── 코드 편집기 화면 (왼쪽·오른쪽 모니터, 노트북) ──
KW = ('let', 'in', 'with', 'import', 'from', 'def', 'return', 'const', 'function', 'if', 'else', 'for', 'async', 'await', 'enable', 'true', 'false')
def code_lines(d, x, y, lines, size, lh, numbers=True):
    f = MONO(size)
    for i, t in enumerate(lines):
        if numbers: d.text((x, y + i * lh), f'{i + 1:>3}', font=f, fill=(78, 84, 98))
        xx = x + (size * 3 if numbers else 0)
        for tok in re.split(r'(\s+|[{}();=.,:"\[\]])', t):
            if not tok: continue
            col = (220, 222, 230)
            if tok.strip() in KW: col = (198, 160, 255)
            elif tok.startswith('"') or tok.endswith('"'): col = (163, 214, 140)
            elif re.fullmatch(r'[0-9.]+', tok.strip() or 'x'): col = (247, 168, 108)
            elif tok in '{}()[];=.,:': col = (137, 221, 255)
            elif tok.strip().startswith('#') or tok.strip().startswith('//'): col = (110, 118, 135)
            d.text((xx, y + i * lh), tok, font=f, fill=col)
            xx += d.textlength(tok, font=f)

def editor(name, W, H, files, lines, side=None, status='NORMAL'):
    im = Image.new('RGB', (W, H), (16, 17, 22)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 38], fill=(11, 12, 15))
    x = 12
    for i, f in enumerate(files):
        tw = d.textlength(f, font=MONO(20)) + 40
        d.rectangle([x, 4, x + tw, 38], fill=(28, 30, 38) if i == 0 else (17, 18, 22)); d.text((x + 20, 21), f, font=MONO(20), fill=(220, 222, 230) if i == 0 else (120, 125, 140), anchor='lm'); x += tw + 4
    split = W * .62 if side else W
    code_lines(d, 20, 60, lines, 24, 36)
    if side:
        d.line([(split, 40), (split, H - 40)], fill=(40, 42, 52), width=2)
        for i, (t, c) in enumerate(side): d.text((split + 24, 60 + i * 34), t, font=MONO(21), fill=c)
    d.rectangle([0, H - 40, W, H], fill=(122, 162, 255)); d.text((16, H - 20), f' {status}  {files[0]}', font=MONO(20, True), fill=(14, 15, 19), anchor='lm')
    d.text((W - 16, H - 20), 'utf-8  ln 12, col 8 ', font=MONO(20, True), fill=(14, 15, 19), anchor='rm')
    im.save(T + name + '.png')

def screens():
    editor('screen_side', 1920, 1080, ['flake.nix', 'home.nix', 'hosts/pve.nix'],
           ['{', '  description = "egowa homelab";', '', '  inputs = {', '    nixpkgs.url = "github:nixos/nixpkgs";', '    home-manager.url = "github:nix-community/home-manager";',
            '    sops-nix.url = "github:Mic92/sops-nix";', '  };', '', '  outputs = { self, nixpkgs, ... }@inputs: {', '    nixosConfigurations.pve = nixpkgs.lib.nixosSystem {',
            '      system = "x86_64-linux";', '      modules = [', '        ./hosts/pve.nix', '        inputs.sops-nix.nixosModules.sops', '      ];', '    };', '  };', '}', '', '# TODO: headscale ACL', ''],
           side=[('$ nix flake check', (220, 222, 230)), ('evaluating...', (130, 136, 150)), ('  checks.x86_64-linux', (130, 136, 150)), ('  ok', (125, 220, 140)), ('', 0),
                 ('$ git status', (220, 222, 230)), ('On branch main', (130, 136, 150)), ('  modified: hosts/pve.nix', (240, 190, 90)), ('', 0),
                 ('$ tailscale status', (220, 222, 230)), ('100.64.0.1  pve    linux', (130, 136, 150)), ('100.64.0.2  arch   linux', (130, 136, 150)), ('100.64.0.4  study  linux', (130, 136, 150))])
    editor('screen_right', 1920, 1080, ['main.js', 'room.css'],
           ['import { WebGLRenderer, Scene } from "three";', '', '// study room: load the baked light', 'const scene = new Scene();', 'const loader = new GLTFLoader();',
            '', 'async function boot() {', '  const meta = await (await fetch("scene.json")).json();', '  const room = await loader.loadAsync("room.glb");', '  room.scene.traverse(o => {',
            '    if (!o.isMesh) return;', '    o.material = baked[o.name];', '  });', '  scene.add(room.scene);', '}', '', 'function frame(now) {', '  renderer.render(scene, camera);',
            '  requestAnimationFrame(frame);', '}', ''])
    im = Image.new('RGB', (1280, 800), (14, 15, 19)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 1280, 30], fill=(30, 31, 36)); d.text((640, 15), 'egowa@study: ~', font=MONO(18), fill=(170, 175, 190), anchor='mm')
    log = ['$ hugo server -D', 'Start building sites …', '                   | KO', '-------------------+-----', '  Pages            |  58', '  Static files     |  14',
           'Built in 412 ms', 'Web Server is available at //localhost:1313/', '', '$ ▌']
    for i, t in enumerate(log): d.text((24, 50 + i * 34), t, font=MONO(22), fill=(125, 220, 140) if 'Built' in t else (210, 212, 220))
    im.save(T + 'screen_laptop.png')

# ── 세로 모니터: 터미널 (웹에서는 실시간 캔버스가 덮는다. 렌더·굽기용) ──
def term_screen():
    W, H = 1080, 1920
    im = Image.new('RGB', (W, H), (14, 15, 19)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 44], fill=(22, 23, 28)); d.text((26, 22), 'journalctl -fu adguardhome', font=MONO(22), fill=(125, 133, 151), anchor='lm')
    d.rounded_rectangle([18, 60, W - 18, H - 30], 14, outline=(122, 162, 255), width=3)
    d.text((44, 100), 'egowa@arch ~ $ journalctl -fu adguardhome', font=MONO(27), fill=(122, 162, 255))
    doms = ['github.com', 'nixos.org', 'tailscale.com', 'jellyfin.home', 'cache.nixos.org', 'archlinux.org']
    for i in range(40):
        d.text((44, 144 + i * 43), f'02:{10 + i // 4:02d}:{(i * 7) % 60:02d} query {doms[i % 6]} A', font=MONO(27), fill=(255, 143, 143) if i % 13 == 7 else (154, 161, 174))
    im.save(T + 'screen_term.png')

# ── 랙 장비 앞면 다섯 단 (아래부터 0~4). LED는 웹에서 깜빡이므로 여기서는 어둡게 ──
def rack_units():
    W, RH = 2048, 384; H = RH * 5
    im = Image.new('RGB', (W, H), (20, 21, 24)); em = Image.new('RGB', (W, H), (0, 0, 0))
    d, e = ImageDraw.Draw(im), ImageDraw.Draw(em)
    for i in range(5):
        y0 = H - (i + 1) * RH
        base = [(34, 35, 39), (28, 29, 33), (36, 37, 41), (30, 31, 35), (26, 27, 30)][i]
        d.rectangle([0, y0, W, y0 + RH], fill=base)
        for y in range(y0, y0 + RH, 4): d.line([(0, y), (W, y)], fill=tuple(c + (y * 3) % 3 for c in base))
        d.rectangle([0, y0, 60, y0 + RH], fill=(18, 18, 20)); d.rectangle([W - 60, y0, W, y0 + RH], fill=(18, 18, 20))
        for sx in (30, W - 30):
            for sy in (y0 + 70, y0 + RH - 70): d.ellipse([sx - 12, sy - 12, sx + 12, sy + 12], fill=(60, 62, 66))
        if i in (1, 3):     # 서버: 드라이브 베이 4칸 + 통풍 구멍
            for k in range(4):
                x = 110 + k * 260; d.rounded_rectangle([x, y0 + 60, x + 230, y0 + RH - 60], 10, fill=(22, 23, 26), outline=(70, 72, 78), width=3)
                d.rectangle([x + 20, y0 + 90, x + 200, y0 + 110], fill=(55, 57, 62))
            for gx in range(1180, 1560, 22):
                for gy in range(y0 + 80, y0 + RH - 80, 22): d.ellipse([gx, gy, gx + 12, gy + 12], fill=(10, 10, 11))
            d.text((1180, y0 + RH - 50), ['', 'pve-01', '', 'pve-02'][i], font=MONO(34, True), fill=(180, 182, 190), anchor='lm')
        elif i == 2:       # 스위치: 포트 16개
            d.text((110, y0 + RH / 2), 'GS316', font=MONO(44, True), fill=(200, 200, 205), anchor='lm')
            for k in range(16):
                x = 420 + k * 70; d.rectangle([x, y0 + 150, x + 56, y0 + 230], fill=(6, 6, 7))
                if k < 12: d.rectangle([x + 4, y0 + 230, x + 52, y0 + 300], fill=(30, 60, 160) if k % 3 else (30, 30, 34))
        elif i == 0:       # UPS
            d.rounded_rectangle([110, y0 + 70, 700, y0 + RH - 70], 14, fill=(14, 15, 17)); d.text((140, y0 + RH / 2), 'UPS 1500', font=MONO(40, True), fill=(160, 165, 175), anchor='lm')
            d.rectangle([760, y0 + 120, 1100, y0 + RH - 120], fill=(10, 30, 40)); e.rectangle([770, y0 + 130, 1090, y0 + RH - 130], fill=(20, 90, 120))
        else:              # 패치 패널
            for k in range(16):
                x = 110 + k * 72; d.rectangle([x, y0 + 140, x + 56, y0 + 220], fill=(8, 8, 9)); d.rectangle([x, y0 + 90, x + 56, y0 + 120], fill=(225, 225, 220))
        # LED 자리 (build.py 의 랙 LED 위치와 맞춘다: u = 0.80 + k*0.0512, 칸 안 높이 0.6875)
        for k in range(4):
            u = (.13 + k * .022 + .215) / .43; cx = u * W; cy = y0 + (1 - .6875) * RH
            d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(18, 18, 20))
            e.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(10, 40, 110) if k % 2 == 0 else (20, 110, 40))
    im.save(T + 'rack_unit.png'); em.save(T + 'rack_unit_em.png')

def notes():
    texts = [['fix DNS', 'cache!'], ['ECH', 'write-up'], ['nix flake', 'update'], ['backup', 'pve-02'], ['git rebase', '-i ?'], ['PR #5', 'review']]
    cols = [(250, 222, 110), (255, 170, 150), (247, 205, 120), (170, 220, 190), (180, 212, 245), (250, 222, 110)]
    for i, (lines, c) in enumerate(zip(texts, cols)):
        W = 256; im = Image.new('RGB', (W, W), c); d = ImageDraw.Draw(im)
        for y in range(W): d.line([(0, y), (W, y)], fill=tuple(int(v * (1 - .12 * y / W)) for v in c))
        d.rectangle([0, 0, W, 40], fill=tuple(int(v * .9) for v in c))
        for k, t in enumerate(lines): d.text((24, 70 + k * 62), t, font=HAND(44), fill=(40, 40, 70))
        im.save(T + f'note{i}.png')

# ── 화이트보드: 홈랩 구성도, git 가지 그림, 할 일 ──
def whiteboard():
    W, H = 2048, 1536
    im = Image.new('RGB', (W, H), (246, 245, 240)); d = ImageDraw.Draw(im)
    INK, RED, BLUE, GREEN = (38, 44, 66), (206, 72, 58), (52, 104, 190), (58, 140, 96)
    def wob(pts, col=INK, w=7):   # 손으로 그은 듯 살짝 흔들리는 선
        out = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 40))
            for k in range(n + 1):
                t = k / n; out.append((x0 + (x1 - x0) * t + rnd.uniform(-3, 3), y0 + (y1 - y0) * t + rnd.uniform(-3, 3)))
        d.line(out, fill=col, width=w, joint='curve')
    def boxed(x, y, w, h, label, col=INK):
        wob([(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)], col); d.text((x + w / 2, y + h / 2), label, font=HAND(58), fill=col, anchor='mm')
    def arrow(a, b, col=INK):
        wob([a, b], col); ang = math.atan2(b[1] - a[1], b[0] - a[0])
        for s in (-.45, .45): wob([b, (b[0] - 36 * math.cos(ang + s), b[1] - 36 * math.sin(ang + s))], col)
    d.text((90, 60), 'homelab', font=HAND(96), fill=INK); wob([(90, 172), (470, 176)], RED, 9)
    boxed(110, 260, 300, 130, 'router'); boxed(560, 260, 300, 130, 'switch')
    boxed(1010, 150, 280, 120, 'pve', BLUE); boxed(1010, 320, 280, 120, 'nas', BLUE); boxed(1010, 490, 280, 120, 'arch', BLUE)
    arrow((410, 325), (555, 325)); arrow((860, 300), (1005, 215)); arrow((860, 325), (1005, 380)); arrow((860, 350), (1005, 545))
    # tailnet 구름
    cx, cy = 300, 600
    pts = [(cx + (190 + 26 * math.sin(a * 5)) * math.cos(a), cy + (92 + 14 * math.sin(a * 5)) * math.sin(a)) for a in [i * math.pi / 30 for i in range(61)]]
    d.line(pts, fill=GREEN, width=7, joint='curve'); d.text((cx, cy), 'tailnet', font=HAND(62), fill=GREEN, anchor='mm')
    arrow((260, 395), (280, 500), GREEN)
    # git 가지
    y0 = 860; d.text((90, y0 - 110), 'git', font=HAND(80), fill=INK)
    wob([(110, y0 + 40), (900, y0 + 40)], INK); wob([(330, y0 + 40), (430, y0 + 170), (700, y0 + 170), (800, y0 + 40)], RED)
    for x in (130, 330, 560, 800, 890): d.ellipse([x - 22, y0 + 18, x + 22, y0 + 62], fill=INK)
    for x in (470, 620): d.ellipse([x - 22, y0 + 148, x + 22, y0 + 192], fill=RED)
    d.text((920, y0 + 40), 'main', font=HAND(54), fill=INK, anchor='lm'); d.text((560, y0 + 235), 'feat/room', font=HAND(54), fill=RED, anchor='mm')
    # 할 일
    x0, y1 = 1400, 720; d.text((x0, y1 - 20), 'TODO', font=HAND(84), fill=INK); wob([(x0, y1 + 92), (x0 + 300, y1 + 96)], BLUE, 9)
    for i, (t, done) in enumerate([('flake update', True), ('DNS cache', True), ('ECH write-up', False), ('backup nas', False), ('sleep', False)]):
        y = y1 + 150 + i * 110; wob([(x0, y), (x0 + 56, y), (x0 + 56, y + 56), (x0, y + 56), (x0, y)], INK, 6)
        if done: wob([(x0 + 8, y + 26), (x0 + 24, y + 46), (x0 + 60, y - 6)], RED, 9)
        d.text((x0 + 90, y + 28), t, font=HAND(60), fill=INK, anchor='lm')
    # 구석의 낙서: 상자 속 방
    bx, by = 1500, 190
    wob([(bx, by + 60), (bx + 130, by), (bx + 260, by + 60), (bx + 130, by + 120), (bx, by + 60)], BLUE, 6)
    wob([(bx, by + 60), (bx, by + 220), (bx + 130, by + 280), (bx + 260, by + 220), (bx + 260, by + 60)], BLUE, 6); wob([(bx + 130, by + 120), (bx + 130, by + 280)], BLUE, 6)
    d.text((bx + 130, by + 350), 'room.glb', font=HAND(50), fill=BLUE, anchor='mm')
    # 지우다 만 자국
    sm = Image.new('L', (W, H), 0); ds = ImageDraw.Draw(sm)
    for _ in range(14):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H); ds.ellipse([x - 220, y - 60, x + 220, y + 60], fill=rnd.randint(8, 22))
    im = Image.composite(Image.new('RGB', (W, H), (200, 204, 214)), im, sm.filter(ImageFilter.GaussianBlur(50)))
    im.filter(ImageFilter.GaussianBlur(.8)).save(T + 'whiteboard.png')

# ── 작은 포스터: 해 지는 언덕 (납작한 색면) ──
def poster():
    W, H = 768, 1024
    im = Image.new('RGB', (W, H), (244, 208, 160)); d = ImageDraw.Draw(im)
    for y in range(H): d.line([(0, y), (W, y)], fill=(int(250 - 40 * y / H), int(196 - 50 * y / H), int(140 + 20 * y / H)))
    d.ellipse([W / 2 - 150, 300, W / 2 + 150, 600], fill=(255, 236, 190))
    for i, (c, base, amp, ph) in enumerate([((214, 124, 96), 600, 60, 0.), ((170, 92, 84), 690, 50, 1.3), ((104, 78, 96), 780, 44, 2.4), ((62, 58, 84), 880, 30, .6)]):
        d.polygon([(0, H)] + [(x, base + amp * math.sin(x / W * math.pi * (1.6 + i * .5) + ph)) for x in range(0, W + 8, 8)] + [(W, H)], fill=c)
    for x, y, s in [(140, 180, 5), (600, 130, 4), (500, 240, 3), (260, 110, 3), (660, 300, 4)]: d.ellipse([x - s, y - s, x + s, y + s], fill=(255, 246, 220))
    im.save(T + 'poster.png')

# ── 걸이판 앞면: 크림색 판에 네모 구멍 줄 (구멍을 도형으로 만들면 몇 픽셀짜리라 멀리서 깜빡인다. 그림으로 그려 텍스처 필터에 맡긴다) ──
def pegboard(w=.85, h=.405, pitch=.076, first=.045, hole=.014, cols=11, rows=5, skip=((.035, .375, .095, .14),)):
    """w×h 미터 판. first: 왼쪽·아래 가장자리에서 첫 구멍 가운데까지. skip: 작은 선반 뒤에 가려 그리지 않는 범위 (x0, x1, z0, z1)."""
    S = 2400; W, H = int(w * S), int(h * S)
    im = Image.new('RGB', (W, H), (241, 227, 203)); d = ImageDraw.Draw(im)
    for ix in range(cols):
        for iz in range(rows):
            x, z = first + ix * pitch, first + iz * pitch
            if any(a < x < b and c < z < e for a, b, c, e in skip): continue
            cx, cy, r = x * S, H - z * S, hole / 2 * S
            d.rounded_rectangle([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], 8, fill=(205, 190, 166))    # 구멍 둘레의 얕은 그늘
            d.rounded_rectangle([cx - r, cy - r, cx + r, cy + r], 6, fill=(52, 44, 40))
    im.filter(ImageFilter.GaussianBlur(1.2)).save(T + 'pegboard.png')


def textiles():
    # 줄마다 바깥 고리를 달리 짠 원형 러그. 무늬를 메시로 쪼개지 않는다.
    im = Image.new('RGB', (1600, 1600), '#b15a38')
    d = ImageDraw.Draw(im)
    ivory, rust, gold, teal = '#f1dbb2', '#c35c3e', '#e7a557', '#386166'
    for r, color in [(787, ivory), (763, teal), (737, ivory), (711, rust), (578, ivory),
                     (563, gold), (540, ivory), (507, teal), (495, ivory), (357, '#e8c496'), (342, ivory)]:
        d.ellipse((800-r,800-r,800+r,800+r), color)
    def pt(r, a):
        return (800+r*math.cos(a),800+r*math.sin(a))
    def lozenge(r, a, h, w, color):
        d.polygon((pt(r+h,a), pt(r,a+w/r), pt(r-h,a), pt(r,a-w/r)), fill=color)
    for i in range(36):
        a = math.tau*i/36
        lozenge(644,a,58,46,ivory)
        lozenge(644,a,32,24,teal if i%2 else gold)
        lozenge(644,a+math.pi/36,17,13,gold)
        if i%2 == 0:
            lozenge(444,a,36,16,rust)
    for i in range(144):
        a = math.tau*i/144
        d.line((pt(774,a),pt(794,a+.012)), '#9c6441', width=4)
    for i in range(12):
        lozenge(160, math.tau*i/12, 150, 36, '#e6b477')
    weave = Image.new('L', im.size, 255)
    lines = ImageDraw.Draw(weave)
    for y in range(1,1600,5):
        lines.line((0,y,1600,y),fill=219,width=2)
    for x in range(1,1600,7):
        lines.line((x,0,x,1600),fill=230)
    ImageChops.multiply(im,weave.convert('RGB')).save(T+'woven.png')

def keyboard():
    # 14 × 5 글자판. 키 하나에 한 칸을 배정한다.
    caps = ['esc 1 2 3 4 5 6 7 8 9 0 - + del', 'tab Q W E R T Y U I O P [ ] /',
            'caps A S D F G H J K L ; : enter', 'shift Z X C V B N M , . ? shift',
            'ctrl alt fn _ alt fn ctrl']
    im = Image.new('RGB', (14*96,5*96), '#f8f1dd')
    d = ImageDraw.Draw(im)
    for row, labels in enumerate(caps):
        keys = labels.split()
        for col, label in enumerate(keys):
            edge = col in (0,len(keys)-1)
            accent = (row == 0 and col == 0) or (row == 2 and col == len(keys)-1)
            color = '#d36139' if accent else '#77988c' if (edge or row==4 and col!=3) else '#f8f1dd'
            x,y = col*96,row*96
            d.rectangle((x,y,x+95,y+95),color)
            if label!='_':
                d.text((x+48,y+45),label,font=MONO(53 if len(label)==1 else 23, True),anchor='mm',
                       fill='#423935' if color=='#f8f1dd' else '#fff1ca')
    im.save(T+'keys.png')

if __name__ == '__main__':
    textiles(); keyboard()
    main_screen(); screens(); term_screen(); rack_units(); notes(); whiteboard(); poster(); pegboard()
    print('ok')
