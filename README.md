# egowa

[egowa.github.io](https://egowa.github.io) 블로그입니다. Hugo로 만들고, `main`에 올리면 GitHub Actions가 GitHub Pages에 배포합니다.

첫 화면은 비 오는 밤의 원룸입니다. 끌어서 좌우로 약 240°(±120°) 둘러볼 수 있고, 창가 책상의 모니터를 누르면 카메라가 다가가 화면 속 글 목록이 뜹니다. 목록은 마우스(가리키기·클릭·휠), 키보드(↑↓ 또는 j k, ↵, Esc), 터치(한 번 눌러 고르고 한 번 더 눌러 열기)로 고릅니다. 책장은 주제 페이지, 신발장 위 코르크 보드는 소개 페이지로 갑니다. 방은 Blender로 모델링하고 조명을 미리 구워(baked lighting) Three.js로 띄웁니다. 그래픽이 약한 기기나 `/#list`에서는 같은 글 목록을 담은 한 단 페이지가 나오고, 글 페이지는 읽기만 생각한 단정한 한 단입니다.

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
| `themes/egowa-room/static/room/` | 방 파일: 구운 라이트맵 6장(webp), 형태(room.glb, meshopt 압축), 위치 정보(scene.json), 창밖 도시, 빗방울, 번들된 뷰어(app.js) |
| `room/blender/` | 방을 만드는 Blender 파이썬 스크립트 (모델링, 굽기, 위치 뽑기, 웹용 변환) |
| `room/web/main.js` | 첫 화면 뷰어 소스 (Three.js) |
| `room/web/pack-glb.mjs` | Blender가 내보낸 room.glb를 웹용으로 줄이는 스크립트 (법선 제거, 양자화, meshopt) |
| `content/` | 글과 소개 페이지 |
| `config/_default/` | 사이트 설정 |

## 방 다시 만들기

Blender는 pip의 `bpy`로 씁니다 (Python 3.13). 텍스처의 글자에는 Pretendard OTF가 필요합니다.

```sh
cd room/blender
python -m venv .venv && . .venv/bin/activate && pip install bpy pillow numpy
PRETENDARD_DIR=/path/to/pretendard/otf python textures.py   # 화면, 패치 패널, 기기 앞면, 창밖 도시 → tex/
python textures.py drops                                    # 렌더용 창 물방울 → tex/droplets.png
python drops.py                                             # 웹 창 빗방울 법선 → tex/drops.png
python build.py --samples 128 --res 1600x1000 --blend out/room.blend   # 장면 만들고 미리보기 렌더
python bake.py --size 2048 --samples 96                     # 조명 굽기, 6묶음 → out/bake/ (CPU 4코어 기준 약 30~40분)
python meta.py out/scene.json                               # 카메라, 화면, 누를 수 있는 물건 위치
(cd ../web && npm install)                                  # room.glb 압축에 쓰는 도구
python pack.py                                              # 웹용으로 줄여 themes/egowa-room/static/room/ 에 넣기
```

뷰어를 고쳤다면 `room/web`에서 `npm install && npm run build`로 `app.js`를 다시 만듭니다.

방에 물건을 더 놓을 때는 `build.py`의 "방 나머지" 부분에 이름이 `f_`로 시작하는 물체를 더하면 `furn` 묶음으로 함께 구워집니다. 누를 수 있게 하려면 `meta.py`의 `hotspots`에 상자를 더하고 `main.js`의 `hot` 목록에 이어 붙입니다.

### 화면

| 첫 화면 | 모니터 속 글 목록 | 고개를 돌리면 |
| --- | --- | --- |
| ![](room/screens/after-home.jpg) | ![](room/screens/after-monitor.jpg) | ![](room/screens/after-back.jpg) |

### 성능

- 장면은 한 프레임에 한 번만 그립니다. 빗방울 유리가 비칠 바깥(도시와 창 둘레)만 반 해상도로 따로 그리고, 유리가 화면 밖이면 건너뜁니다.
- 후처리는 직접 짠 짧은 체인(밝은 곳 1/4·1/8 번짐, 합성 한 번)입니다.
- 해상도는 기기 배율 그대로(최대 2배)에서 시작하고, 정말 느릴 때(60fps 기준 41fps 아래)만 한 단계씩 내립니다. CSS 1픽셀(1배) 아래로는 내리지 않고, 내려간 상한은 20초 뒤 풀립니다. 텍스처를 올린 직후처럼 잠깐 튀는 프레임은 판단에서 뺍니다. `?pr=1`처럼 주면 고정합니다.
- 4초 동안 손대지 않으면 30fps로 쉬고, 기본 페이지(`#list`)나 숨은 탭에서는 아예 멈춥니다.
- 모니터를 줌하면 글 목록은 3D 텍스처가 아니라 화면 위에 정확히 얹은 2D 캔버스(`#screen-hd`)에 기기 픽셀 그대로 그립니다. 3D 해상도와 상관없이 글자가 또렷하고, 목록을 오가는 동안 큰 텍스처를 다시 올리지 않습니다. 화면을 가리는 포스트잇 자리는 비워 둡니다(`scene.json`의 `screen_occluders`).

| 예전(해상도가 0.5배로 떨어졌을 때) | 지금 |
| --- | --- |
| ![](room/screens/sharp-before.jpg) | ![](room/screens/sharp-after.jpg) |

예전 사이트들은 브랜치에 남아 있습니다. Hugo + Blowfish 판은 `backup/hugo-blowfish`, 비주얼노벨 풍 판은 이 변경 직전의 `main` 기록에 있습니다.
