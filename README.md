# pico-os-blog

[pico-os](https://github.com/Kimu1109/pico-os)(Raspberry Pi Pico 2 W で動く自作のタッチGUI OS)の利用者が書いた記事を集めて、
<https://kimu1109.github.io/pico-os-blog/> に載せるサイトです。

- **誰でも書けます。** 記事は GitHub のプルリクエスト(PR)で投稿します。
- **どの記事も2つの形で読めます。** パソコンやスマホのブラウザ向けの HTML と、pico-os の **Markdown ブラウザ**向けの `.md`
  (アドレスに `https://kimu1109.github.io/pico-os-blog/index.md` を入れる)。
- 新しい記事は管理者が読んでから載せます。自分の記事を直すだけなら、検査に通れば自動で載ります。

## 記事を投稿する

1. このリポジトリを fork する(GitHub の画面だけでもできます)
2. `content/articles/<記事のid>/index.md` に記事を書く。画像は同じフォルダに置く
3. 初めてなら `data/authors/<GitHubのアカウント>.toml` に名前を書く(下の「作者の登録」)
4. PR を出す。検査(`投稿の検査`)が結果をコメントします

手元で見た目を確かめるときは、pico-os を隣に置いて Hugo(0.140.2)で動かします。

```sh
git clone https://github.com/Kimu1109/pico-os ../pico-os   # テーマ部品 picoos-md を使うため
hugo server                                                # http://localhost:1313/
python3 script/blog.py lint                                # 検査と同じ決まりで全部の記事を見る
```

## 記事の書き方

```markdown
+++
title = "Lua で時計アプリを作る"
description = "pico.timer と Label だけで作る最小の時計"
date = 2026-12-02
author = "your-github-name"
tags = ["lua", "tutorial"]
license = "CC-BY-4.0"
+++

本文は Markdown で書きます。

![画面](screen.png)
```

| キー | 要る | 決まり |
|---|---|---|
| `title` | 要る | 80字まで |
| `description` | | 160字まで。一覧と記事の頭に出る |
| `date` | 要る | `2026-12-02` の形(引用符なし)。未来の日付はその日まで公開しない |
| `lastmod` | | 直した日(同じ形) |
| `author` | 要る | 自分の GitHub のアカウントを**英小文字で**。`data/authors/` に登録があること |
| `tags` | | 5個まで。英小文字・数字・`-` で24字まで(URL にそのまま入れるため) |
| `license` | 要る | `CC-BY-4.0` / `CC-BY-SA-4.0` / `CC-BY-NC-4.0` / `CC0-1.0` / `MIT` / `all-rights-reserved` |
| `draft` | | `true` なら公開しない |

これ以外のキー(`url`・`aliases`・`slug` 等)は使えません(他のページの場所を奪えてしまうため)。

- **記事の id**(フォルダの名前)は英小文字・数字・`-` で63字まで。URL になります(`/articles/<id>/`)
- **置けるファイル**は `index.md` と画像(`.png` `.jpg` `.jpeg` `.gif`)だけ。フォルダの中にフォルダは作れません。
  `index.md` は 64KB まで、画像は1枚 1MB まで、合わせて 4MB・20ファイルまで
- **画像**は記事と同じフォルダのファイルを名前だけで書く(`![説明](screen.png)`)。外のサイトの画像は使えません。
  端末向けには公開のときに `.pimg` へ変換します(GIF も端末で見られるようになります)
- **リンク**は `http`・`https`・`mailto` と、他の記事への相対リンク(`../<id>/`)
- **使えないもの**: HTML のタグ(`<br>` 等)と Hugo の shortcode(`{{< … >}}`)。どちらも端末では読めません。
  コードとして見せたいときは `` ` `` やコードブロックで囲めば使えます
- 端末の Markdown ブラウザが解く記法は、見出し(`#`〜`###`)・段落・箇条書き・番号付きリスト・チェックボックス・引用・
  コードブロック・水平線・表(4列まで。5列以上は箇条書きに直して出します)・画像・リンク・強調・インラインのコードです
  (pico-os の [docs/spec/PROTOCOL.md](https://github.com/Kimu1109/pico-os/blob/main/docs/spec/PROTOCOL.md)「2. 文書の取得」)。
  長い記事は端末向けに自動で `index.md` / `index-2.md` … に分けます
- 記事の著作権は作者のものです。`license` で、読む人に許すことを選んでください

## 作者の登録

`data/authors/<GitHubのアカウント(英小文字)>.toml`

```toml
name = "表示する名前"            # 要る。40字まで
bio = "ひとことの紹介"            # 200字まで
url = "https://example.com/"    # https:// で始まるもの
```

作者のページは `/author/<アカウント>/` にできます。登録と変更は管理者が見ます(なりすましを防ぐため)。

## マージの決まり

次の**全部**を満たす PR は自動でマージします。1つでも外れると `needs-review` のラベルが付き、管理者が読んでからマージします。

- 変えたのが `content/articles/<id>/` の中だけ(`data/authors/`・`status.tsv`・`layouts/`・`.github/` 等に触れていない)
- 変えた記事が全部 main に**もうある**記事で、その `author` が PR を出した人。`author` を変えていない
  (自分の記事を消すのも自動でマージします)
- 検査に通る。公開を止めた記事(`status.tsv`)でない。下書きの PR でない

**新しい記事・新しい作者・作者の登録の変更は、必ず人が見ます。** 見るところ: pico-os に関係のある話か・
宣伝や荒らしでないか・他の人の文章や画像を勝手に使っていないか・個人の情報が出ていないか・なりすましでないか。

検査(`.github/workflows/check.yml`)は main の `script/blog.py` が PR の中身をデータとして読むだけで、**PR の中身は実行しません。**
Hugo でのビルドと端末の上限の確かめは別の `test.yml`(読むだけの権限)がします。

## 取り下げ(管理者)

`status.tsv` に1行足して main へ入れると、次の公開から外れます。

```
<記事のid>	hidden	<理由>     公開しない(作者が直して出し直せる。直した PR は人が見る)
<記事のid>	blocked	<理由>     公開しない。更新も受け付けない
```

記事のフォルダごと消してもかまいません(git の履歴には残ります)。著作権や個人の情報に関わる削除の依頼は Issue で受けます。

## 仕組み

```
PR ──check.yml(main の script/blog.py が pr/ を読む)──> 自動マージ / needs-review
main ──publish.yml──> blog.py lint・prepare(status.tsv の記事を外す)
                      ──Hugo──> _site/**/index.html(layouts/)
                                _site/**/index.md (テーマ部品 picoos-md。pico-os の server/docs/hugo/picoos-md)
                      ──picoos_md.py --built──> 画像の .pimg・端末の上限(8KB・128ブロック)の検査
                      ──> GitHub Pages
```

| 置き場所 | 中身 |
|---|---|
| `content/articles/<id>/` | 記事(`index.md` と画像) |
| `data/authors/<login>.toml` | 作者 |
| `status.tsv` | 公開を止めた記事(管理者だけが変える) |
| `layouts/` `static/` | HTML の見た目(pico-os の Lua API リファレンスと同じ色と線)と `.md` の一覧・記事の頭 |
| `script/blog.py` | 検査(`check`/`lint`)と公開の前の準備(`prepare`)。標準ライブラリだけ |
| `tests/` | `script/blog.py` のテスト(`python3 -m unittest discover -s tests`) |

- 端末からの**検索は無い**(Pages は静的なので検索の口を置けず、ホストの頭でもないので `/.well-known/pico-os` も置けない)。
  代わりにトップの新着・記事の一覧・タグ・作者のページから辿る
- テーマ部品は pico-os の main から取る(写さない)。pico-os 側で picoos-md を変えたら、ここの `test.yml` を回して確かめる

## 管理者の準備(1回だけ)

1. **Pages**: Settings → Pages → Source を「GitHub Actions」にする
2. **ルールセット**: Settings → Rules → main に「Require a pull request before merging」(承認の数は0。人が見る PR は管理者がマージする)と、
   「Require status checks to pass」に `検査と判定` を付ける(`テストとビルド` も足すと、ビルドが壊れる PR を止められる)。force push と削除は禁止
3. **ラベル**: `needs-review` を作る(無くても初めて付けるときにできる)
4. **Actions の権限**: Settings → Actions → General → Workflow permissions の「Allow GitHub Actions to create and approve pull requests」は要らない。
   fork からの PR のワークフローは「Require approval for first-time contributors」のままでよい(`check.yml` は `pull_request_target` なので承認なしで動く)
