# egowa

[egowa.github.io](https://egowa.github.io) 블로그입니다. Hugo로 만들고, `main`에 올리면 GitHub Actions가 GitHub Pages에 배포합니다.

첫 화면은 비 오는 밤의 서재입니다. 사방을 책장이 둘러싼 방의 모퉁이에 L자 책상과 모니터 셋, 초록 갓 스탠드, 작은 서버 랙이 있습니다. 끌어서 좌우로 약 240°(±120°) 둘러볼 수 있고, 가운데 모니터를 누르면 카메라가 다가가 화면 속 글 목록이 뜹니다. 목록은 마우스(가리키기·클릭·휠), 키보드(↑↓ 또는 j k, ↵, Esc), 터치(한 번 눌러 고르고 한 번 더 눌러 열기)로 고릅니다. 사다리 책장은 주제 페이지, 책상 모퉁이 벽의 식물 그림 액자는 소개 페이지로 갑니다. 방은 Blender로 모델링하고 조명을 미리 구워(baked lighting) Three.js로 띄웁니다. 그래픽이 약한 기기나 `/#list`에서는 같은 글 목록을 담은 한 단 페이지가 나오고, 글 페이지는 읽기만 생각한 단정한 한 단입니다.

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
| `themes/egowa-room/static/room/` | 방 파일: 구역별로 구운 라이트맵 8장(webp), 형태(room.glb, meshopt 압축), 위치 정보(scene.json), 창밖 밤거리, 빗방울, 번들된 뷰어(app.js) |
| `room/blender/` | 방을 만드는 Blender 파이썬 스크립트 (모델링, 굽기, 위치 뽑기, 웹용 변환) |
| `room/web/main.js` | 첫 화면 뷰어 소스 (Three.js) |
| `room/web/pack-glb.mjs` | Blender가 내보낸 room.glb를 웹용으로 줄이는 스크립트 (법선 제거, 양자화, meshopt) |
| `content/` | 글과 소개 페이지 |
| `config/_default/` | 사이트 설정 |

## 방 다시 만들기

Blender 5.x로 만듭니다 (`blender.exe -b --python 스크립트 -- 인자`, 또는 pip의 `bpy`로 `python 스크립트`). 굽기는 NVIDIA GPU가 있으면 OptiX로 돌고, 없으면 CPU로 돕니다. 텍스처의 글자는 시스템 글꼴(맑은 고딕, JetBrains Mono, Georgia, Ink Free 등)을 찾아 쓰고, 없으면 `room/blender/fonts/`에 넣어 두면 됩니다.

```sh
cd room/blender
python fetch.py                     # Poly Haven(CC0) 헤링본 마루 텍스처 → tex/ph/
python textures.py                  # 모니터 화면, 랙 장비 앞면, 창밖 밤거리, 식물 그림, 포스트잇, 러그 → tex/
python drops.py                     # 웹 창 빗방울 법선 → tex/drops.png
blender -b --python build.py -- --cam main --blend out/room.blend   # 장면 만들기 (--render 1 이면 미리보기 렌더)
blender -b --python bake.py -- --samples 320                         # 구역별로 빛 굽기 → out/bake/ (RTX 4060 노트북 기준 약 15분)
blender -b --python meta.py -- out/scene.json                        # 카메라, 화면, LED, 누를 수 있는 물건 위치
(cd ../web && npm install)                                           # room.glb 압축에 쓰는 도구
python pack.py                                                       # 웹용으로 줄여 themes/egowa-room/static/room/ 에 넣기
```

뷰어를 고쳤다면 `room/web`에서 `npm install && npm run build`로 `app.js`를 다시 만듭니다.

- 방의 모든 물체는 `build.py`에서 이름 접두사로 구역이 정해지고(`bake.py`의 `GROUPS`), 구역마다 라이트맵 한 장으로 굽습니다: 사다리 책장(`n1`), 책상 위 선반(`nook`), 책상(`desk`, 4096), 동쪽 책장과 스탠드 구석(`e1`), 남·서쪽 책장과 문(`s1w`), 벽(`shell`), 바닥(`floor`), 천장(`ceiling`).
- 카메라 자리가 고정이므로 반사광까지 그 자리에서 본 대로 굽습니다. 라이트맵 해상도는 카메라에서 가까운 면에 더 주고, 어느 자리에서도 등지는 면은 내보내기 전에 지웁니다.
- 책은 `fill_shelf`가 칸마다 선 책, 기댄 책, 눕힌 더미, 작은 소품을 무작위로 채웁니다 (시드 고정이라 매번 같습니다).
- 누를 수 있게 하려면 `meta.py`의 `hotspots`에 상자를 더하고 `main.js`의 `hot` 목록에 이어 붙입니다.

### 화면

| 첫 화면 | 모니터 속 글 목록 |
| --- | --- |
| ![](room/screens/library-home.jpg) | ![](room/screens/library-monitor.jpg) |
| **왼쪽: 비 오는 창과 서버 랙** | **오른쪽: 책장과 스탠드 구석** |
| ![](room/screens/library-window.jpg) | ![](room/screens/library-right.jpg) |

### 성능

- 장면은 한 프레임에 한 번만 그립니다. 빗방울 유리가 비칠 바깥(도시와 창 둘레)만 반 해상도로 따로 그리고, 유리가 화면 밖이면 건너뜁니다.
- 후처리는 직접 짠 짧은 체인(밝은 곳 1/4·1/8 번짐, 합성 한 번)입니다.
- 해상도는 기기 배율 그대로(최대 2배)에서 시작하고, 정말 느릴 때(60fps 기준 41fps 아래)만 한 단계씩 내립니다. CSS 1픽셀(1배) 아래로는 내리지 않고, 내려간 상한은 20초 뒤 풀립니다. 텍스처를 올린 직후처럼 잠깐 튀는 프레임은 판단에서 뺍니다. `?pr=1`처럼 주면 고정합니다.
- 4초 동안 손대지 않으면 30fps로 쉬고, 기본 페이지(`#list`)나 숨은 탭에서는 아예 멈춥니다.
- 모니터를 줌하면 글 목록은 3D 텍스처가 아니라 화면 위에 정확히 얹은 2D 캔버스(`#screen-hd`)에 기기 픽셀 그대로 그립니다. 3D 해상도와 상관없이 글자가 또렷하고, 목록을 오가는 동안 큰 텍스처를 다시 올리지 않습니다. 화면을 가리는 포스트잇 자리는 비워 둡니다(`scene.json`의 `screen_occluders`).
- 4096 라이트맵(책상, 책장 넷)은 휴대폰(터치 위주이거나 화면이 작은 기기)에서 절반 크기 판(`bake_*_m.webp`)을 받습니다.

예전 사이트들은 브랜치에 남아 있습니다. Hugo + Blowfish 판은 `backup/hugo-blowfish`, 비주얼노벨 풍 판과 비 오는 원룸 판은 이 변경 직전의 `main` 기록에 있습니다.
