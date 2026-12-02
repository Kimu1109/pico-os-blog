#!/usr/bin/env python3
"""pico-os ブログの投稿(PR)の検査と、公開の前の準備。標準ライブラリだけで動く(Python 3.11 以上。tomllib を使う)。

    check   … PR の中身(--pr)を main(--base)と比べて検査し、自動でマージしてよいかを判定する(check.yml)
    lint    … 1つのツリーの全部の記事と作者を検査する(手元での確かめと、公開の前)
    prepare … status.tsv で公開しない記事を、公開のためのツリーから消す(publish.yml。CI の使い捨ての checkout にだけ使う)

決まりは README.md「記事の書き方」「マージの決まり」。PR の中身は読むだけで実行しない(check.yml は main のこの道具で pr/ を読む)。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

ARTICLES = Path("content/articles")
AUTHORS = Path("data/authors")
STATUS = Path("status.tsv")

ID_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62})$")
# GitHub のアカウント(英数字と -、39字まで)。ファイル名と front matter では英小文字で書く
LOGIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,38})$")
# タグは英小文字・数字・-(URL のパスにそのまま入れるため。本体の URL のパスは 255 バイトまで)
TAG_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,23})$")
FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif"}
MAX_FILES = 20
MAX_ARTICLE_BYTES = 64 * 1024
MAX_IMAGE_BYTES = 1024 * 1024
MAX_TOTAL_BYTES = 4 * 1024 * 1024
MAX_AUTHOR_BYTES = 2048
MAX_TAGS = 5

# layouts/partials/blog/license.html と揃える
LICENSES = ["CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "CC0-1.0", "MIT", "all-rights-reserved"]
STATUSES = {"-", "hidden", "blocked"}

# front matter に書いてよいキー。url・aliases・slug・outputs 等は他のページの場所を奪えるので断る
ARTICLE_KEYS = {
    "title": True, "date": True, "author": True, "license": True,
    "description": False, "lastmod": False, "tags": False, "draft": False,
}
AUTHOR_KEYS = {"name": True, "bio": False, "url": False}


# ---------------------------------------------------------------- ツリーを読む

def list_files(root: Path) -> dict[str, Path]:
    """root の下のファイル(.git を除く)を {相対パス: 実のパス}。リンクも1つのファイルとして載せる(検査で断る)"""
    out: dict[str, Path] = {}
    if not root.is_dir():
        return out
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        d = Path(dirpath)
        if d == root:
            dirnames[:] = [n for n in dirnames if n != ".git"]
            filenames = [n for n in filenames if n != ".git"]  # worktree では .git がファイル
        for n in list(dirnames):
            if (d / n).is_symlink():
                out[(d / n).relative_to(root).as_posix()] = d / n
                dirnames.remove(n)
        for n in filenames:
            out[(d / n).relative_to(root).as_posix()] = d / n
    return out


def same_file(a: Path | None, b: Path | None) -> bool:
    if a is None or b is None:
        return a is b
    if a.is_symlink() or b.is_symlink():
        return a.is_symlink() and b.is_symlink() and os.readlink(a) == os.readlink(b)
    return a.read_bytes() == b.read_bytes()


def read_status(root: Path) -> dict[str, tuple[str, str]]:
    """status.tsv を {記事のid: (状態, 理由)}。形の誤りは ValueError"""
    out: dict[str, tuple[str, str]] = {}
    p = root / STATUS
    if not p.is_file():
        return out
    for no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) < 2 or not ID_RE.match(cols[0]) or cols[1] not in STATUSES:
            raise ValueError(f"status.tsv の {no} 行目の形が違います(<id> TAB <{'/'.join(sorted(STATUSES))}> TAB <理由>)")
        out[cols[0]] = (cols[1], cols[2] if len(cols) > 2 else "")
    return out


# ---------------------------------------------------------------- 記事

def split_front_matter(text: str) -> tuple[str, str] | None:
    """+++ で囲んだ TOML の front matter と本文に分ける。無ければ None"""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "+++":
        return None
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "+++":
            return "\n".join(lines[1:i]), "\n".join(lines[i + 1:])
    return None


FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def strip_code(body: str) -> list[tuple[int, str]]:
    """コードブロックとインラインのコードを除いた行を (行番号, 行) で返す(HTML・shortcode・リンクの検査に使う)"""
    out = []
    fence = None
    for no, line in enumerate(body.split("\n"), 1):
        m = FENCE_RE.match(line)
        if fence:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip()[len(m.group(1)):].strip():
                fence = None
            continue
        if m:
            fence = m.group(1)
            continue
        if line.startswith("    ") or line.startswith("\t"):
            continue  # 字下げのコードブロック(箇条書きの続きも含むが、見落としても HTML は Hugo が出さない)
        out.append((no, re.sub(r"(`+)(?:(?!\1).)*?\1", "", line)))
    return out


HTML_RE = re.compile(r"<(?:/?[A-Za-z][A-Za-z0-9-]*(?:[\s/>]|$)|!--|![A-Za-z]|\?)")
SHORTCODE_RE = re.compile(r"\{\{[<%]")
LINK_RE = re.compile(r"(!?)\[(?:[^\]\\]|\\.)*\]\(\s*<?([^)\s>]*)>?(?:\s+[\"'(][^)]*)?\)")
REFDEF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)")
AUTOLINK_RE = re.compile(r"<([A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*)>")


def check_link(target: str, is_image: bool, files: set[str], where: str, errors: list[str]) -> None:
    if not target:
        errors.append(f"{where}: リンク先が空です")
        return
    scheme = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):", target)
    if is_image:
        if scheme or target.startswith("/") or "/" in target.split("#")[0].split("?")[0]:
            errors.append(f"{where}: 画像は記事と同じフォルダのファイルを名前だけで書いてください({target})")
        elif target not in files:
            errors.append(f"{where}: 画像 {target} が記事のフォルダにありません")
        return
    if scheme:
        if scheme.group(1).lower() not in ("http", "https", "mailto"):
            errors.append(f"{where}: リンクに使えるのは http・https・mailto だけです({target})")
        return
    if target.startswith("//"):
        errors.append(f"{where}: リンクは https:// から書いてください({target})")
    # 相対のリンク(他の記事 ../<id>/ 等)は Hugo と picoos-md が書き換えるので、ここでは見ない


def check_article(root: Path, aid: str, errors: list[str]) -> dict | None:
    """root の content/articles/<aid>/ を検査し、front matter を返す(読めなければ None)。誤りは errors へ足す"""
    where = f"content/articles/{aid}"
    if not ID_RE.match(aid):
        errors.append(f"{where}: 記事の id は英小文字・数字・- で 63 字までにしてください")
    d = root / ARTICLES / aid
    if d.is_symlink() or not d.is_dir():
        errors.append(f"{where}: フォルダではありません")
        return None
    names: set[str] = set()
    total = 0
    for p in sorted(d.iterdir()):
        rel = f"{where}/{p.name}"
        if p.is_symlink():
            errors.append(f"{rel}: リンクは置けません")
            continue
        if p.is_dir():
            errors.append(f"{rel}: 記事のフォルダの中にフォルダは置けません")
            continue
        if not FILE_RE.match(p.name):
            errors.append(f"{rel}: ファイル名は英数字と . - _ で 64 字まで(. で始めない)にしてください")
            continue
        ext = p.suffix.lower()
        size = p.stat().st_size
        total += size
        if p.name == "index.md":
            if size > MAX_ARTICLE_BYTES:
                errors.append(f"{rel}: 本文が大きすぎます({size} バイト。{MAX_ARTICLE_BYTES} まで)")
        elif ext in IMAGE_EXTS:
            if size > MAX_IMAGE_BYTES:
                errors.append(f"{rel}: 画像が大きすぎます({size} バイト。{MAX_IMAGE_BYTES} まで)")
            elif not looks_like_image(p, ext):
                errors.append(f"{rel}: 拡張子と中身の形式が合いません")
        else:
            errors.append(f"{rel}: 置けるのは index.md と画像(.png .jpg .jpeg .gif)だけです")
        names.add(p.name)
    if len(names) > MAX_FILES:
        errors.append(f"{where}: ファイルが多すぎます({len(names)} 個。{MAX_FILES} まで)")
    if total > MAX_TOTAL_BYTES:
        errors.append(f"{where}: 合わせて大きすぎます({total} バイト。{MAX_TOTAL_BYTES} まで)")
    if "index.md" not in names:
        errors.append(f"{where}: index.md がありません")
        return None

    md = d / "index.md"
    try:
        text = md.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        errors.append(f"{where}/index.md: UTF-8 で書いてください")
        return None
    text = text.replace("\r\n", "\n")
    parts = split_front_matter(text)
    if parts is None:
        errors.append(f"{where}/index.md: 頭に +++ で囲んだ front matter(TOML)を書いてください")
        return None
    try:
        fm = tomllib.loads(parts[0])
    except tomllib.TOMLDecodeError as e:
        errors.append(f"{where}/index.md: front matter を読めません({e})")
        return None
    check_article_fields(root, f"{where}/index.md", fm, errors)
    check_body(parts[1], names, f"{where}/index.md", errors, line_offset=parts[0].count("\n") + 2)
    return fm


def looks_like_image(p: Path, ext: str) -> bool:
    head = p.read_bytes()[:12]
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return head.startswith(b"GIF87a") or head.startswith(b"GIF89a")
    return False


def text_field(fm: dict, key: str, limit: int, where: str, errors: list[str]) -> None:
    v = fm.get(key)
    if v is None:
        return
    if not isinstance(v, str) or not v.strip():
        errors.append(f"{where}: {key} は空でない文字列にしてください")
    elif len(v) > limit:
        errors.append(f"{where}: {key} が長すぎます({len(v)} 字。{limit} 字まで)")
    elif any(ord(c) < 0x20 for c in v):
        errors.append(f"{where}: {key} に改行や制御文字は入れられません")


def check_article_fields(root: Path, where: str, fm: dict, errors: list[str]) -> None:
    for k in fm:
        if k not in ARTICLE_KEYS:
            errors.append(f"{where}: front matter の {k} は使えません(使えるのは {', '.join(ARTICLE_KEYS)})")
    for k, need in ARTICLE_KEYS.items():
        if need and k not in fm:
            errors.append(f"{where}: front matter に {k} を書いてください")
    text_field(fm, "title", 80, where, errors)
    text_field(fm, "description", 160, where, errors)
    for k in ("date", "lastmod"):
        if k in fm and not isinstance(fm[k], (dt.date, dt.datetime)):
            errors.append(f"{where}: {k} は 2026-12-02 の形(引用符なし)で書いてください")
    a = fm.get("author")
    if "author" in fm:
        if not isinstance(a, str) or not LOGIN_RE.match(a):
            errors.append(f"{where}: author は GitHub のアカウントを英小文字で1つ書いてください")
        elif not (root / AUTHORS / f"{a}.toml").is_file():
            errors.append(f"{where}: 作者 {a} の登録(data/authors/{a}.toml)がありません")
    if "license" in fm and fm["license"] not in LICENSES:
        errors.append(f"{where}: license は {', '.join(LICENSES)} のどれかにしてください")
    tags = fm.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        errors.append(f"{where}: tags は文字列の並び([\"lua\", \"game\"])で書いてください")
    else:
        if len(tags) > MAX_TAGS:
            errors.append(f"{where}: tags は {MAX_TAGS} 個までです")
        for t in tags:
            if not TAG_RE.match(t):
                errors.append(f"{where}: タグ {t!r} は英小文字・数字・- で 24 字までにしてください")
        if len(set(tags)) != len(tags):
            errors.append(f"{where}: tags に同じものが2つあります")
    if "draft" in fm and not isinstance(fm["draft"], bool):
        errors.append(f"{where}: draft は true か false にしてください")


def check_body(body: str, files: set[str], where: str, errors: list[str], line_offset: int = 0) -> None:
    for no, line in strip_code(body):
        at = f"{where}:{no + line_offset}"
        if HTML_RE.search(AUTOLINK_RE.sub("", line)):
            errors.append(f"{at}: HTML のタグは使えません(コードとして見せるなら ` で囲んでください)")
        if SHORTCODE_RE.search(line):
            errors.append(f"{at}: Hugo の shortcode は使えません")
        for m in LINK_RE.finditer(line):
            check_link(m.group(2), m.group(1) == "!", files, at, errors)
        m = REFDEF_RE.match(line)
        if m:
            check_link(m.group(1), False, files, at, errors)
        for m in AUTOLINK_RE.finditer(line):
            check_link(m.group(1), False, files, at, errors)


# ---------------------------------------------------------------- 作者

def check_author(root: Path, login: str, errors: list[str]) -> dict | None:
    where = f"data/authors/{login}.toml"
    if not LOGIN_RE.match(login):
        errors.append(f"{where}: ファイル名は GitHub のアカウントを英小文字で書いてください")
        return None
    p = root / AUTHORS / f"{login}.toml"
    if p.is_symlink() or not p.is_file():
        errors.append(f"{where}: ファイルではありません")
        return None
    if p.stat().st_size > MAX_AUTHOR_BYTES:
        errors.append(f"{where}: 大きすぎます({MAX_AUTHOR_BYTES} バイトまで)")
        return None
    try:
        a = tomllib.loads(p.read_bytes().decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        errors.append(f"{where}: 読めません({e})")
        return None
    for k in a:
        if k not in AUTHOR_KEYS:
            errors.append(f"{where}: {k} は使えません(使えるのは {', '.join(AUTHOR_KEYS)})")
    for k, need in AUTHOR_KEYS.items():
        if need and k not in a:
            errors.append(f"{where}: {k} を書いてください")
    text_field(a, "name", 40, where, errors)
    text_field(a, "bio", 200, where, errors)
    text_field(a, "url", 200, where, errors)
    if isinstance(a.get("url"), str) and not a["url"].startswith("https://"):
        errors.append(f"{where}: url は https:// から書いてください")
    return a


# ---------------------------------------------------------------- check(PR の判定)

def classify(path: str) -> tuple[str, str]:
    """変わったパスを ('article', id) / ('author', login) / ('other', path) に分ける"""
    p = path.split("/")
    if len(p) >= 4 and p[0] == "content" and p[1] == "articles":
        return "article", p[2]
    if len(p) == 3 and p[0] == "data" and p[1] == "authors" and p[2].endswith(".toml"):
        return "author", p[2][: -len(".toml")]
    return "other", path


def judge(base: Path, pr: Path, user: str) -> dict:
    """PR を検査して {ok, errors, automerge, reasons, changed} を返す"""
    errors: list[str] = []
    reasons: list[str] = []
    user = user.lower()

    bf, pf = list_files(base), list_files(pr)
    changed = sorted(p for p in set(bf) | set(pf) if not same_file(bf.get(p), pf.get(p)))
    if not changed:
        return {"ok": False, "errors": ["main と同じで、変えたファイルがありません"], "automerge": False, "reasons": [], "changed": []}

    for p, real in pf.items():
        if p in changed and real.is_symlink():
            errors.append(f"{p}: リンクは置けません")

    articles: set[str] = set()
    authors: set[str] = set()
    for p in changed:
        kind, name = classify(p)
        if kind == "article":
            articles.add(name)
        elif kind == "author":
            authors.add(name)
        else:
            reasons.append(f"記事と作者の外のファイルを変えています: {p}")

    try:
        status = read_status(base)
    except ValueError as e:
        status = {}
        errors.append(f"main の {e}")
    if STATUS.as_posix() in changed:
        try:
            read_status(pr)
        except ValueError as e:
            errors.append(str(e))

    for aid in sorted(articles):
        in_base = (base / ARTICLES / aid).is_dir()
        in_pr = (pr / ARTICLES / aid).exists() or (pr / ARTICLES / aid).is_symlink()
        st = status.get(aid, ("-", ""))[0]
        old = None
        if in_base:
            old = read_front_matter(base / ARTICLES / aid / "index.md")
        owner = old.get("author") if isinstance(old, dict) else None
        if st == "blocked":
            errors.append(f"記事 {aid} は管理者が止めています(status.tsv)。更新は受け付けません")
        elif st == "hidden":
            reasons.append(f"記事 {aid} は公開を止めているので、管理者が見ます")
        if not in_pr:
            if owner != user:
                reasons.append(f"記事 {aid} を消すのは作者({owner or '不明'})ではありません")
            continue
        fm = check_article(pr, aid, errors)
        new_owner = fm.get("author") if isinstance(fm, dict) else None
        if not in_base:
            reasons.append(f"新しい記事です({aid})")
            if new_owner and new_owner != user:
                reasons.append(f"記事 {aid} の author({new_owner})が PR を出した人({user})と違います")
        else:
            if owner != user:
                reasons.append(f"記事 {aid} の作者({owner or '不明'})でない人の変更です")
            if new_owner != owner:
                reasons.append(f"記事 {aid} の author を {owner} から {new_owner} へ変えています")

    for login in sorted(authors):
        in_pr = (pr / AUTHORS / f"{login}.toml").exists()
        if in_pr:
            check_author(pr, login, errors)
        if not (base / AUTHORS / f"{login}.toml").is_file():
            reasons.append(f"新しい作者の登録です({login})")
        else:
            reasons.append(f"作者の登録を変えています({login})")
        if login != user:
            reasons.append(f"PR を出した人({user})とは別の作者({login})の登録です")

    # 消した作者を、残った記事が使っていないか
    for login in authors:
        if not (pr / AUTHORS / f"{login}.toml").exists():
            for aid in sorted(os.listdir(pr / ARTICLES)) if (pr / ARTICLES).is_dir() else []:
                fm = read_front_matter(pr / ARTICLES / aid / "index.md")
                if isinstance(fm, dict) and fm.get("author") == login:
                    errors.append(f"作者 {login} を消すと、記事 {aid} の作者がいなくなります")

    reasons = list(dict.fromkeys(reasons))
    return {
        "ok": not errors,
        "errors": errors,
        "automerge": not errors and not reasons,
        "reasons": reasons,
        "changed": changed,
    }


def read_front_matter(p: Path) -> dict | None:
    try:
        parts = split_front_matter(p.read_bytes().decode("utf-8").replace("\r\n", "\n"))
        return tomllib.loads(parts[0]) if parts else None
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None


def lint(root: Path) -> list[str]:
    """ツリーの全部の記事・作者・status.tsv を検査する"""
    errors: list[str] = []
    try:
        read_status(root)
    except ValueError as e:
        errors.append(str(e))
    if (root / AUTHORS).is_dir():
        for p in sorted((root / AUTHORS).iterdir()):
            if p.suffix == ".toml":
                check_author(root, p.stem, errors)
            else:
                errors.append(f"data/authors/{p.name}: 置けるのは <アカウント>.toml だけです")
    if (root / ARTICLES).is_dir():
        for p in sorted((root / ARTICLES).iterdir()):
            if p.name == "_index.md":
                continue
            check_article(root, p.name, errors)
    return errors


def summary_md(r: dict) -> str:
    lines = ["## 投稿の検査", ""]
    if not r["ok"]:
        lines += ["### 検査に落ちました", ""] + [f"- {e}" for e in r["errors"]]
    elif r["automerge"]:
        lines += ["検査に通りました。自動でマージできます。"]
    else:
        lines += ["検査に通りました。管理者が見ます。", ""] + [f"- {x}" for x in r["reasons"]]
    lines += ["", "<details><summary>変えたファイル</summary>", ""] + [f"- `{p}`" for p in r["changed"]] + ["", "</details>"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- prepare(公開の前)

def prepare(root: Path) -> list[str]:
    """公開しない記事(status.tsv の hidden・blocked)のフォルダを消し、消したものの id を返す"""
    removed = []
    for aid, (st, _) in sorted(read_status(root).items()):
        d = root / ARTICLES / aid
        if st in ("hidden", "blocked") and d.is_dir():
            shutil.rmtree(d)
            removed.append(aid)
    return removed


# ---------------------------------------------------------------- 入口

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="PR を検査して自動マージの判定をする")
    c.add_argument("--base", type=Path, required=True, help="main のツリー")
    c.add_argument("--pr", type=Path, required=True, help="PR のツリー(データとして読むだけ)")
    c.add_argument("--user", required=True, help="PR を出した GitHub のアカウント")
    c.add_argument("--out", type=Path, help="結果の JSON")
    c.add_argument("--summary", type=Path, help="結果の Markdown を足すファイル($GITHUB_STEP_SUMMARY)")
    l = sub.add_parser("lint", help="1つのツリーの全部の記事と作者を検査する")
    l.add_argument("--root", type=Path, default=Path("."))
    p = sub.add_parser("prepare", help="公開しない記事を消す(CI の使い捨ての checkout にだけ使う)")
    p.add_argument("--root", type=Path, default=Path("."))
    a = ap.parse_args(argv)

    if a.cmd == "check":
        r = judge(a.base, a.pr, a.user)
        if a.out:
            a.out.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        if a.summary:
            with open(a.summary, "a", encoding="utf-8") as f:
                f.write(summary_md(r))
        print(summary_md(r))
        return 0 if r["ok"] else 1
    if a.cmd == "lint":
        errors = lint(a.root)
        for e in errors:
            print(e)
        print(f"誤り {len(errors)} 件")
        return 1 if errors else 0
    if a.cmd == "prepare":
        for aid in prepare(a.root):
            print(f"公開しない: {aid}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
