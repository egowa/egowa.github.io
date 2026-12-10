# egowa log

비주얼노벨 타이틀 화면처럼 꾸민 [egowa.github.io](https://egowa.github.io) 블로그입니다. Hugo로 만들고, `main`에 올리면 GitHub Actions가 GitHub Pages에 배포합니다.

## 글 쓰기

```sh
hugo new content posts/새-글-이름/index.md   # 초안 만들기 (draft = true)
hugo server -D                               # http://localhost:1313 에서 미리보기
```

- 글은 `content/posts/<이름>/index.md` 페이지 번들입니다. 같은 폴더의 `featured.png`(jpg, webp, svg)가 목록 카드 썸네일이 되고, 없으면 하늘 배경을 잘라 씁니다.
- front matter의 `tags`는 글 목록의 태그 칩과 검색에 쓰입니다. `description`을 적으면 카드 요약으로 쓰고, 없으면 본문 앞부분을 씁니다.
- 코드 블록 위 이름표는 언어 이름이고, ```` ```nix {title="configuration.nix"} ````처럼 바꿀 수 있습니다.
- 글 속 미오 메모:

  ```md
  {{< mio >}}리눅스에서만 안 닿으면 --accept-routes를 빠뜨린 거예요.{{< /mio >}}
  {{< mio warn >}}경고 상자{{< /mio >}}
  {{< mio tip >}}팁 상자{{< /mio >}}
  ```

## 구성

| 위치 | 내용 |
| --- | --- |
| `themes/egowa-vn/` | 이 블로그 전용 테마 (레이아웃, CSS, JS) |
| `assets/img/bg/` | 배경 CG 낮, 노을, 밤 |
| `assets/img/mio/` | 안내 캐릭터 미오 표정 4장과 얼굴 아이콘 |
| `content/about/` | 소개 페이지 |
| `config/_default/` | 사이트 설정 |

방문자는 오른쪽 위 설정에서 시간대(낮, 노을, 밤, 시계 따라), 움직임 효과, 날씨(빛 입자, 꽃잎, 비), 대사 속도를 바꿀 수 있고, 설정은 그 브라우저에 저장됩니다.

예전 Hugo + Blowfish 사이트는 `backup/hugo-blowfish` 브랜치에 그대로 남아 있습니다.
