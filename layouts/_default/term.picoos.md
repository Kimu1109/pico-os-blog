{{- $here := partial "picoos/dirs.html" . -}}
{{- $head := slice -}}
{{- if eq .Data.Plural "author" -}}
  {{- with index site.Data.authors (lower .Data.Term) }}{{ with .bio }}{{ $head = $head | append (plainify .) }}{{ end }}{{ end -}}
  {{- $head = $head | append (printf "GitHub: @%s" .Data.Term) -}}
{{- end -}}
{{- partial "blog/md.html" (dict "page" . "head" $head "body" (partial "blog/md-list.html" (dict "from" $here.dir "pages" .Pages.ByDate.Reverse))) -}}
