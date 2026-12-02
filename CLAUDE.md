# CLAUDE.md — pico-os-blog

pico-os の利用者が書いた記事を GitHub Pages に載せるサイト(投稿は PR)。置き方・決まり・管理者の手順は `README.md`。
本体は別リポジトリ [kimu1109/pico-os](https://github.com/Kimu1109/pico-os)。形は pico-os-apps(アプリストアの投稿)に揃えてある。

## 決まり

- **`.github/workflows/check.yml` は PR の中身を実行しない**(`pull_request_target` で main の `script/blog.py` が `pr/` をデータとして読む)。
  PR の中身を動かす手順(Hugo のビルド・PR の中のスクリプト・`pr/` の設定を読む道具)を足さないこと。
  PR の中身を動かす確かめは `test.yml`(`pull_request`・読むだけの権限・Secret なし)。こちらに書き込みの権限や Secret を足さないこと。
- `.md`(端末の Markdown ブラウザ向け)はテーマ部品 picoos-md(pico-os の `server/docs/hugo/picoos-md`)で作る。
  **テーマ部品はここへ写さない**(CI が pico-os の main を隣に取る。手元も `../pico-os`)。直すのは pico-os 側。
- 記事の決まり(front matter のキー・ファイル・リンク)を変えたら、`script/blog.py`・`tests/test_blog.py`・README.md「記事の書き方」を揃える。
  ライセンスの一覧は `script/blog.py` の `LICENSES` と `layouts/partials/blog/license.html`(テストが照合する)。
- 変えたら `python3 -m unittest discover -s tests` と、Hugo(0.140.2)でビルドして `python3 ../pico-os/server/docs/hugo/picoos_md.py --built <出力>` を回す。
- コメント・文書は日本語。
