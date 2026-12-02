{{- /* タグ・作者の一覧(.md)。記事の多い順 */ -}}
{{- $here := partial "picoos/dirs.html" . -}}
{{- $isAuthor := eq .Data.Plural "author" -}}
{{- $lines := slice -}}
{{- range .Data.Terms.ByCount -}}
  {{- $t := .Page -}}
  {{- $count := .Count -}}
  {{- with $t.OutputFormats.Get "picoos" -}}
    {{- $name := cond $isAuthor (partial "blog/author-name.html" $t.Data.Term) (print "#" $t.LinkTitle) -}}
    {{- $lines = $lines | append (printf "- [%s(%d)](%s)" $name $count (partial "picoos/relpath.html" (dict "from" $here.dir "to" (path.Dir .RelPermalink) "file" "index.md"))) -}}
  {{- end -}}
{{- end -}}
{{- $head := slice -}}
{{- with .Description }}{{ $head = $head | append (plainify .) }}{{ end -}}
{{- partial "blog/md.html" (dict "page" . "head" $head "body" ((delimit $lines "\n") | default "まだありません。")) -}}
