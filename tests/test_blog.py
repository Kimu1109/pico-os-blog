"""script/blog.py のテスト。python3 -m unittest discover -s tests"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "script"))
import blog  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16

ARTICLE = """+++
title = "テスト"
date = 2026-12-01
author = "{author}"
tags = ["lua"]
license = "CC-BY-4.0"
+++

本文です。

![絵](a.png)
"""


class Tree:
    """main と PR の2つのツリーを作る"""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp())
        self.base = self.dir / "base"
        self.pr = self.dir / "pr"
        for root in (self.base, self.pr):
            self.author(root, "alice")
            self.author(root, "bob")
            (root / "status.tsv").write_text("# 状態\n", encoding="utf-8")

    def author(self, root, login, body=None):
        p = root / "data/authors" / f"{login}.toml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body or f'name = "{login.title()}"\n', encoding="utf-8")

    def article(self, root, aid, author="alice", text=None, image=True):
        d = root / "content/articles" / aid
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.md").write_text(text or ARTICLE.format(author=author), encoding="utf-8")
        if image:
            (d / "a.png").write_bytes(PNG)
        return d

    def both(self, aid, author="alice"):
        self.article(self.base, aid, author)
        self.article(self.pr, aid, author)

    def judge(self, user="alice"):
        return blog.judge(self.base, self.pr, user)

    def close(self):
        shutil.rmtree(self.dir)


class JudgeTest(unittest.TestCase):
    def setUp(self):
        self.t = Tree()

    def tearDown(self):
        self.t.close()

    def test_own_update_is_automerged(self):
        self.t.both("hello")
        d = self.t.pr / "content/articles/hello"
        (d / "index.md").write_text(ARTICLE.format(author="alice") + "\n追記\n", encoding="utf-8")
        r = self.t.judge("Alice")  # アカウントの大文字小文字は見ない
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["automerge"], r)

    def test_new_article_needs_review(self):
        self.t.article(self.t.pr, "hello")
        r = self.t.judge()
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["automerge"])
        self.assertIn("新しい記事", r["reasons"][0])

    def test_someone_elses_article_needs_review(self):
        self.t.both("hello")
        (self.t.pr / "content/articles/hello/index.md").write_text(ARTICLE.format(author="alice") + "x\n", encoding="utf-8")
        r = self.t.judge("bob")
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["automerge"])

    def test_taking_over_author_needs_review(self):
        self.t.both("hello")
        (self.t.pr / "content/articles/hello/index.md").write_text(ARTICLE.format(author="bob"), encoding="utf-8")
        r = self.t.judge("alice")
        self.assertFalse(r["automerge"])

    def test_own_delete_is_automerged(self):
        self.t.both("hello")
        shutil.rmtree(self.t.pr / "content/articles/hello")
        r = self.t.judge("alice")
        self.assertTrue(r["automerge"], r)
        self.assertFalse(self.t.judge("bob")["automerge"])

    def test_other_files_need_review(self):
        self.t.both("hello")
        (self.t.pr / "hugo.toml").write_text("x = 1\n", encoding="utf-8")
        r = self.t.judge()
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["automerge"])

    def test_author_file_needs_review(self):
        self.t.author(self.t.pr, "carol")
        r = self.t.judge("carol")
        self.assertTrue(r["ok"], r)
        self.assertFalse(r["automerge"])

    def test_blocked_article_is_refused(self):
        self.t.both("hello")
        (self.t.base / "status.tsv").write_text("hello\tblocked\tspam\n", encoding="utf-8")
        (self.t.pr / "status.tsv").write_text("hello\tblocked\tspam\n", encoding="utf-8")
        (self.t.pr / "content/articles/hello/index.md").write_text(ARTICLE.format(author="alice") + "x\n", encoding="utf-8")
        r = self.t.judge()
        self.assertFalse(r["ok"])

    def test_no_change(self):
        self.t.both("hello")
        self.assertFalse(self.t.judge()["ok"])

    def test_symlink_is_refused(self):
        d = self.t.article(self.t.pr, "hello")
        (d / "b.png").symlink_to("/etc/passwd")
        r = self.t.judge()
        self.assertFalse(r["ok"])

    def test_removing_author_with_articles_is_refused(self):
        self.t.both("hello")
        (self.t.pr / "data/authors/alice.toml").unlink()
        r = self.t.judge()
        self.assertFalse(r["ok"])


class ArticleTest(unittest.TestCase):
    def setUp(self):
        self.t = Tree()

    def tearDown(self):
        self.t.close()

    def errors(self, text, image=True, aid="hello"):
        self.t.article(self.t.pr, aid, text=text, image=image)
        errs = []
        blog.check_article(self.t.pr, aid, errs)
        return errs

    def fm(self, extra="", **over):
        f = {"title": '"テスト"', "date": "2026-12-01", "author": '"alice"', "license": '"CC-BY-4.0"'}
        f.update(over)
        head = "".join(f"{k} = {v}\n" for k, v in f.items() if v is not None)
        return f"+++\n{head}{extra}+++\n\n本文\n"

    def test_ok(self):
        self.assertEqual(self.errors(ARTICLE.format(author="alice")), [])

    def test_missing_front_matter(self):
        self.assertTrue(self.errors("本文だけ\n"))

    def test_required_keys(self):
        self.assertTrue(self.errors(self.fm(license=None)))
        self.assertTrue(self.errors(self.fm(title=None)))

    def test_forbidden_keys(self):
        for extra in ('url = "/"\n', 'aliases = ["/"]\n', 'slug = "x"\n', 'outputs = ["HTML"]\n'):
            self.assertTrue(self.errors(self.fm(extra)), extra)

    def test_unknown_author(self):
        self.assertTrue(self.errors(self.fm(author='"nobody"')))
        self.assertTrue(self.errors(self.fm(author='"Alice"')))

    def test_bad_license_and_tags(self):
        self.assertTrue(self.errors(self.fm(license='"GPL"')))
        self.assertTrue(self.errors(self.fm('tags = ["日本語"]\n')))
        self.assertTrue(self.errors(self.fm('tags = ["a","b","c","d","e","f"]\n')))
        self.assertEqual(self.errors(self.fm('tags = ["lua", "game-dev"]\n')), [])

    def test_date_must_be_toml_date(self):
        self.assertTrue(self.errors(self.fm(date='"2026-12-01"')))

    def test_html_is_refused(self):
        self.assertTrue(self.errors(self.fm() + "<script>alert(1)</script>\n"))
        self.assertTrue(self.errors(self.fm() + "<!-- x -->\n"))
        self.assertTrue(self.errors(self.fm() + "a <img src=x onerror=y> b\n"))

    def test_html_in_code_is_ok(self):
        body = self.fm() + "`<b>` は太字\n\n```html\n<script></script>\n```\n\n<https://example.com/> と a < b\n"
        self.assertEqual(self.errors(body), [])

    def test_shortcode_is_refused(self):
        self.assertTrue(self.errors(self.fm() + '{{< youtube abc >}}\n'))
        self.assertEqual(self.errors(self.fm() + '```\n{{< youtube abc >}}\n```\n'), [])

    def test_links(self):
        self.assertTrue(self.errors(self.fm() + "[x](javascript:alert(1))\n"))
        self.assertTrue(self.errors(self.fm() + "[x]: javascript:alert(1)\n"))
        self.assertTrue(self.errors(self.fm() + "<javascript:alert(1)>\n"))
        self.assertEqual(self.errors(self.fm() + "[x](https://example.com) [y](../other/)\n"), [])

    def test_images(self):
        self.assertTrue(self.errors(self.fm() + "![x](https://example.com/a.png)\n"))
        self.assertTrue(self.errors(self.fm() + "![x](missing.png)\n"))
        self.assertTrue(self.errors(self.fm() + "![x](../other/a.png)\n"))

    def test_files(self):
        d = self.t.article(self.t.pr, "hello")
        (d / "run.sh").write_text("x", encoding="utf-8")
        (d / "fake.png").write_text("not png", encoding="utf-8")
        (d / ".hidden").write_text("x", encoding="utf-8")
        errs = []
        blog.check_article(self.t.pr, "hello", errs)
        self.assertEqual(len(errs), 3, errs)

    def test_bad_id(self):
        self.assertTrue(self.errors(ARTICLE.format(author="alice"), aid="Hello_World"))


class AuthorAndStatusTest(unittest.TestCase):
    def setUp(self):
        self.t = Tree()

    def tearDown(self):
        self.t.close()

    def test_author_fields(self):
        root = self.t.pr
        self.t.author(root, "carol", 'name = "C"\nurl = "http://x"\n')
        errs = []
        blog.check_author(root, "carol", errs)
        self.assertTrue(errs)
        self.t.author(root, "carol", 'name = "C"\nemail = "a@b"\n')
        errs = []
        blog.check_author(root, "carol", errs)
        self.assertTrue(errs)
        self.t.author(root, "carol", 'name = "C"\nbio = "こんにちは"\nurl = "https://x.example"\n')
        errs = []
        blog.check_author(root, "carol", errs)
        self.assertEqual(errs, [])

    def test_prepare_removes_hidden(self):
        root = self.t.pr
        self.t.article(root, "a")
        self.t.article(root, "b")
        self.t.article(root, "c")
        (root / "status.tsv").write_text("a\thidden\t理由\nb\tblocked\t理由\nc\t-\t\n", encoding="utf-8")
        self.assertEqual(blog.prepare(root), ["a", "b"])
        self.assertTrue((root / "content/articles/c").is_dir())

    def test_bad_status(self):
        (self.t.pr / "status.tsv").write_text("a\tgone\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            blog.read_status(self.t.pr)


class RepoTest(unittest.TestCase):
    def test_repository_passes_lint(self):
        root = Path(__file__).resolve().parent.parent
        self.assertEqual(blog.lint(root), [])

    def test_license_list_matches_template(self):
        root = Path(__file__).resolve().parent.parent
        tpl = (root / "layouts/partials/blog/license.html").read_text(encoding="utf-8")
        for lic in blog.LICENSES:
            self.assertIn(f'"{lic}"', tpl, lic)


if __name__ == "__main__":
    unittest.main()
