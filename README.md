# egowa

[egowa.github.io](https://egowa.github.io) 블로그입니다. Hugo로 만들고, `main`에 올리면 GitHub Actions가 GitHub Pages에 배포합니다.

첫 화면은 유리 상자에 담긴 작은 작업실입니다. 벽 두 면이 만나는 모퉁이에 L자 책상과 모니터 둘, 따뜻한 스탠드, 꼬마전구, 작은 서버 랙이 있는 둥글둥글한 미니어처를 바깥에서 비스듬히 내려다봅니다. 끌어서 좌우 약 ±42°, 위아래로 돌려 볼 수 있고, 휠(터치는 두 손가락)로 가까이 갑니다. 가운데 모니터를 누르면 카메라가 다가가 화면 속 글 목록이 뜹니다. 목록은 마우스(가리키기·클릭·휠), 키보드(↑↓ 또는 j k, ↵, Esc), 터치(한 번 눌러 고르고 한 번 더 눌러 열기)로 고릅니다. 낮은 책장은 주제 페이지, 화이트보드는 소개 페이지, 서버 랙은 GitHub로 갑니다. 방은 Blender로 모델링하고 조명을 미리 구워(baked lighting) Three.js로 띄웁니다. 그래픽이 약한 기기나 `/#list`에서는 같은 글 목록을 담은 한 단 페이지가 나오고, 글 페이지는 읽기만 생각한 단정한 한 단입니다.

## 글 쓰기

```sh
hugo new content posts/새-글-이름/index.md   # 초안 만들기 (draft = true)
hugo server -D                               # http://localhost:1313 에서 미리보기
```

- 글은 `content/posts/<이름>/index.md` 페이지 번들입니다. 같은 폴더의 `featured.png`(jpg, webp)는 링크 미리보기(og:image)에 쓰입니다.
- front matter의 `tags`는 주제 페이지(`/tags/`)에 모입니다. `description`을 적으면 요약으로 쓰고, 없으면 본문 앞부분을 씁니다.
- 코드 블록 위 이름표는 언어 이름이고, ```` ```nix {title="configuration.nix"} ````처럼 바꿀 수 있습니다.
- 첫 화면 기본 페이지의 인사와 소개는 `config/_default/hugo.toml`의 `params.hello`, `params.intro`에 있습니다.

## 구성

| 위치 | 내용 |
| --- | --- |
| `themes/egowa-room/` | 이 블로그 전용 테마. `layouts/home.html`이 3D 방 첫 화면, 나머지는 글 페이지 |
| `themes/egowa-room/static/room/` | 방 파일: 묶음별로 구운 라이트맵 7장(webp), 형태(room.glb, meshopt 압축), 위치 정보(scene.json), 번들된 뷰어(app.js). 첫 화면이 이 파일들 주소에 같은 판 번호(`?v=`)를 붙여, 방을 바꾼 직후 캐시에 남은 예전 파일과 섞이지 않게 합니다 |
| `room/blender/` | 방을 만드는 Blender 파이썬 스크립트 (모델링, 굽기, 위치 뽑기, 웹용 변환) |
| `room/web/main.js` | 첫 화면 뷰어 소스 (Three.js) |
| `room/web/pack-glb.mjs` | Blender가 내보낸 room.glb를 웹용으로 줄이는 스크립트 (법선 제거, 양자화, meshopt) |
| `content/` | 글과 소개 페이지 |
| `config/_default/` | 사이트 설정 |

## 방 다시 만들기

Blender 5.x로 만듭니다 (`blender.exe -b --python 스크립트 -- 인자`). 굽기는 NVIDIA GPU가 있으면 OptiX로 돌고, 없으면 CPU로 돕니다. 텍스처의 글자는 시스템 글꼴(맑은 고딕, JetBrains Mono, Ink Free 등)을 찾아 쓰고, 없으면 `room/blender/fonts/`에 넣어 두면 됩니다.

```sh
cd room/blender
python textures.py                  # 모니터 화면, 랙 장비 앞면, 화이트보드, 포스트잇, 포스터 → tex/
blender -b --python build.py -- --glass 0 --blend out/room.blend    # 장면 만들기 (--render 1 --cam home|desk|low|monitor 이면 미리보기 렌더)
blender -b --python check.py                                         # 물체끼리 파고들거나 떠 있는 곳이 없는지 검사
blender -b --python bake.py -- --samples 320                         # 묶음별로 빛 굽기 → out/bake/ (--only desk,stuff 처럼 일부만 다시 구울 수 있다)
blender -b --python meta.py -- out/scene.json                        # 카메라 둘레, 유리 상자, 화면, LED, 누를 수 있는 물건 위치
(cd ../web && npm install)                                           # room.glb 압축에 쓰는 도구
python pack.py                                                       # 웹용으로 줄여 themes/egowa-room/static/room/ 에 넣기
```

뷰어를 고쳤다면 `room/web`에서 `npm install && npm run build`로 `app.js`를 다시 만듭니다.

- 방의 모든 물체는 `build.py`에서 이름 접두사로 묶음이 정해지고(`bake.py`의 `GROUPS`), 묶음마다 라이트맵 한 장으로 굽습니다: 탁자(`table`), 벽·바닥판·받침(`shell`), 마루와 러그(`floor`), 의자(`chair`), 벽 선반·걸이판·화이트보드(`wall`, 4096), 책장·랙·바닥 소품(`stuff`, 4096), 책상(`desk`, 4096).
- 유리 상자는 굽지 않습니다. 웹에서 판 다섯 장짜리 셰이더로 그립니다 (보는 각도에 따라 달라지는 반사, 빛줄기, 모서리 반짝임). `build.py --glass 1`은 미리보기 렌더에만 유리를 넣습니다.
- 반사광은 처음 보는 자리에서 본 대로 굽습니다. 라이트맵 해상도는 바깥에서 보이는 면에 고르게 주고 모니터 둘레에 더 줍니다. 돌려 볼 수 있는 범위와 모니터 앞 어느 자리에서도 등지는 면은 내보내기 전에 지웁니다.
- 의자는 혼자 한 묶음입니다. 모니터로 다가갈 때 시야를 가리지 않게 웹에서 흐리게 지웁니다.
- 소품을 옮기거나 더했으면 `check.py`를 돌립니다. 서로 3mm 넘게 파고든 물체 쌍과, 받치는 면에서 4mm 넘게 뜬 물건을 적어 줍니다 (랙에 꽂힌 랜선, 고리에 걸린 열쇠처럼 일부러 맞물린 것과 벽에 붙은 물건은 사람이 가려 읽습니다). 다리와 상판처럼 한 가구 안에서 일부러 끼운 이음새는 건너뛰는데, 새 가구를 만들었으면 `CHECK_ALL=1`로 그 안쪽까지 한 번 훑어봅니다 (의자 받침이 방석을 뚫거나 헤드폰 머리띠가 귀덮개를 뚫는 것은 그래야 보입니다). 구역을 확대해 보려면 `build.py --render 1 --look x,y,z --view 방위각,높이각,거리`를 씁니다.
- UV 펴기는 섬이 많은 묶음에서 실행할 때마다 조금씩 다르게 나옵니다. 그래서 `bake.py`는 편 결과를 `out/bake/uvl_*.npy`에 적어 두고, `--only`로 일부만 다시 구울 때 나머지 묶음에는 지난번 UV를 그대로 씁니다. 형태가 바뀐 묶음은 반드시 `--only`에 넣어야 하고(빠뜨리면 멈추고 알려 줍니다), 헷갈리면 `--only` 없이 전부 굽습니다.
- 굽고 나서 노이즈를 지울 때 검은 바탕이 UV 섬 가장자리 여백에 스며듭니다. `pack.py`가 섬 바깥을 섬 가장자리 색으로 다시 채웁니다 (`out/bake/uv_*.npy`의 UV 삼각형으로 섬 안팎을 가립니다).
- 라이트맵의 UV 섬 사이에는 틈(0.3%)을 두고 그만큼 색을 번지게 굽습니다. 뷰어는 구운 텍스처를 한 단계쯤 또렷한 밉맵으로 읽습니다. 둘 다 잎이나 작은 소품 가장자리에 이웃 섬 색이 스미지 않게 하려는 것입니다.
- 몇 픽셀짜리 무늬는 도형으로 만들지 않습니다. 걸이판 구멍은 판 앞면에 붙인 그림(`textures.py`의 `pegboard`)입니다. 작은 도형은 카메라가 조금만 움직여도 깜빡이고, 그림은 텍스처 필터가 부드럽게 처리합니다.
- 누를 수 있게 하려면 `meta.py`의 `hotspots`에 상자를 더하고 `main.js`의 `hot` 목록에 이어 붙입니다.

### 화면

| 첫 화면 | 모니터 속 글 목록 |
| --- | --- |
| ![](room/screens/diorama-home.jpg) | ![](room/screens/diorama-monitor.jpg) |
| **왼쪽으로 돌려 본 모습** | **가까이 당겨 본 책상** |
| ![](room/screens/diorama-left.jpg) | ![](room/screens/diorama-desk.jpg) |

### 성능

- 장면은 한 프레임에 한 번만 그립니다. 방은 구운 텍스처를 바른 묶음 일곱 개와 유리 셰이더 하나입니다.
- 장면은 MSAA로 그립니다 (기기 배율 1.75 이상이면 2배, 그보다 낮으면 4배). 자판이나 전선 같은 가는 도형의 깜빡임을 줄이려는 것입니다.
- 후처리는 직접 짠 짧은 체인(밝은 곳 1/4·1/8 번짐, 미니어처 사진처럼 화면 위아래를 흐리는 반 해상도 판, 합성 한 번)입니다.
- 해상도는 기기 배율 그대로(최대 2배)에서 시작하고, 정말 느릴 때(60fps 기준 41fps 아래)만 한 단계씩 내립니다. CSS 1픽셀(1배) 아래로는 내리지 않고, 내려간 상한은 20초 뒤 풀립니다. 텍스처를 올린 직후처럼 잠깐 튀는 프레임은 판단에서 뺍니다. `?pr=1`처럼 주면 고정합니다.
- 4초 동안 손대지 않으면 30fps로 쉬고, 기본 페이지(`#list`)나 숨은 탭에서는 아예 멈춥니다.
- 모니터를 줌하면 글 목록은 3D 텍스처가 아니라 화면 위에 정확히 얹은 2D 캔버스(`#screen-hd`)에 기기 픽셀 그대로 그립니다. 3D 해상도와 상관없이 글자가 또렷하고, 목록을 오가는 동안 큰 텍스처를 다시 올리지 않습니다. 화면 가장자리를 가리는 포스트잇 자리는 비워 둡니다(`scene.json`의 `screen_occluders`).
- 4096 라이트맵(책상, 벽 선반, 바닥 소품)은 휴대폰(터치 위주이거나 화면이 작은 기기)에서 절반 크기 판(`bake_*_m.webp`)을 받습니다.

예전 사이트들은 브랜치에 남아 있습니다. Hugo + Blowfish 판은 `backup/hugo-blowfish`, 비주얼노벨 풍 판, 비 오는 원룸 판, 밤의 서재 판은 `main`의 지난 기록에 있습니다.
