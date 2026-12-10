# egowa

[egowa.github.io](https://egowa.github.io) 블로그입니다. Hugo로 만들고, `main`에 올리면 GitHub Actions가 GitHub Pages에 배포합니다.

첫 화면은 비 오는 밤, 원룸 창가의 홈랩 책상입니다. 오른쪽 랙의 패치 패널 포트 하나가 글 하나라서, 포트를 누르면 카메라가 모니터로 다가가 그 글을 띄웁니다. 방은 Blender로 모델링하고 조명을 미리 구워(baked lighting) Three.js로 띄웁니다. 그래픽이 약한 기기나 `/#list`에서는 같은 글 목록을 담은 한 단 페이지가 나오고, 글 페이지는 읽기만 생각한 단정한 한 단입니다.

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
| `themes/egowa-room/static/room/` | 방 파일: 구운 라이트맵(webp), 형태(room.glb), 위치 정보(scene.json), 창밖 도시, 빗방울, 번들된 뷰어(app.js) |
| `room/blender/` | 방을 만드는 Blender 파이썬 스크립트 (모델링, 굽기, 위치 뽑기, 웹용 변환) |
| `room/web/main.js` | 첫 화면 뷰어 소스 (Three.js) |
| `content/` | 글과 소개 페이지 |
| `config/_default/` | 사이트 설정 |

## 방 다시 만들기

Blender는 pip의 `bpy`로 씁니다 (Python 3.13). 텍스처의 글자에는 Pretendard OTF가 필요합니다.

```sh
cd room/blender
python -m venv .venv && . .venv/bin/activate && pip install bpy pillow numpy
PRETENDARD_DIR=/path/to/pretendard/otf python textures.py   # 화면, 패치 패널, 기기 앞면, 창밖 도시 → tex/
python drops.py                                             # 창 빗방울 → tex/drops.png
python build.py --samples 128 --res 1600x1000 --blend out/room.blend   # 장면 만들고 미리보기 렌더
python bake.py --size 2048 --samples 96                     # 조명 굽기 → out/bake/ (CPU 4코어 기준 약 30분)
python meta.py out/scene.json                               # 카메라, 화면, 포트 위치
python pack.py                                              # 웹용으로 줄여 themes/egowa-room/static/room/ 에 넣기
```

뷰어를 고쳤다면 `room/web`에서 `npm install && npm run build`로 `app.js`를 다시 만듭니다.

패치 패널에는 포트가 16개이고 최신 글 15편이 왼쪽부터 놓입니다. 글이 15편을 넘으면 오래된 글은 모니터 화면의 목록과 기본 페이지에서 찾을 수 있습니다. 포트 번호 인쇄는 `textures.py`에서 바꾼 뒤 다시 구우면 됩니다.

예전 사이트들은 브랜치에 남아 있습니다. Hugo + Blowfish 판은 `backup/hugo-blowfish`, 비주얼노벨 풍 판은 이 변경 직전의 `main` 기록에 있습니다.
