{{- $here := partial "picoos/dirs.html" . -}}
{{- $posts := (where site.RegularPages "Section" "articles").ByDate.Reverse -}}
{{- $find := slice -}}
{{- range slice "articles" "tags" "author" -}}
  {{- with site.GetPage . -}}
    {{- $s := . -}}
    {{- with .OutputFormats.Get "picoos" -}}
      {{- $find = $find | append (printf "- [%s](%s)" $s.Title (partial "picoos/relpath.html" (dict "from" $here.dir "to" (path.Dir .RelPermalink) "file" "index.md"))) -}}
    {{- end -}}
  {{- end -}}
{{- end -}}
{{- $body := print "## 新着\n\n" (partial "blog/md-list.html" (dict "from" $here.dir "pages" (first site.Params.recent $posts))) "\n\n## 探す\n\n" (delimit $find "\n") -}}
{{- /* pico-os のトップは HTML なので、端末で読める Lua API の .md へ張る */ -}}
{{- $body = print $body "\n\n## pico-os\n\n" (printf "- [Lua API のリファレンス](%s)" site.Params.luaApiMd) -}}
{{- $head := slice (print site.Params.description "。記事の投稿は GitHub の kimu1109/pico-os-blog へプルリクエストで。") -}}
{{- partial "blog/md.html" (dict "page" . "head" $head "body" $body) -}}
