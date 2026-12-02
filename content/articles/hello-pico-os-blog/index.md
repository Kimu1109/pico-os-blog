+++
title = "pico-os ブログをはじめました"
description = "このサイトの読み方と、記事の投稿のしかた"
date = 2026-12-02
author = "kimu1109"
tags = ["pico-os", "news"]
license = "CC-BY-4.0"
+++

pico-os の利用者が書いた記事を集めるサイトです。どの記事も、パソコンのブラウザと pico-os の **Markdown ブラウザ**の両方で読めます。

## 端末で読む

Markdown ブラウザのアドレスに、記事の `index.md` のURLを入れます。

```
https://kimu1109.github.io/pico-os-blog/index.md
```

各ページの下にも、そのページの `.md` のURLを出しています。

## 書く

記事は GitHub のプルリクエストで投稿します。

1. このリポジトリを fork する
2. `content/articles/<記事のid>/index.md` に記事を書く(画像は同じフォルダへ)
3. 初めてなら `data/authors/<GitHubのアカウント>.toml` に名前を書く
4. プルリクエストを出す

新しい記事は管理者が読んでから載せます。自分の記事を直すだけなら、検査に通れば自動で載ります。
詳しい決まりはリポジトリの README にあります。

## 書ける記法

画像は記事と同じフォルダに置いて、相対パスで書きます。

![サンプルの画像](screen.png)

見出し・段落・箇条書き・表・コード・引用・リンク・画像が使えます。

| 記法 | 例 |
|---|---|
| 強調 | `**太字**` |
| コード | `` `pico.create("Button")` `` |
| リンク | `[pico-os](https://github.com/Kimu1109/pico-os)` |

> HTML のタグと Hugo の shortcode は使えません(端末では読めないため)。

```lua
local label = pico.create("Label")
pico.set(label, "text", "こんにちは")
```
