+++
title = '{{ replace .File.ContentBaseName "-" " " | title }}'
date = {{ .Date }}
draft = true
# 글 목록 카드와 검색에 쓰이는 태그 (예: ['NixOS', 'Tailscale'])
tags = []
# 목록 카드에 보일 한두 문장 요약. 비워 두면 본문 앞부분을 씁니다.
# description = ''
+++

<!-- 목록 썸네일은 이 폴더의 featured.png(또는 .jpg/.webp/.svg)를 씁니다. 없으면 하늘 배경을 잘라 씁니다. -->
