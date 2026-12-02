{{- $here := partial "picoos/dirs.html" . -}}
{{- $head := slice -}}
{{- with .Description }}{{ $head = $head | append (plainify .) }}{{ end -}}
{{- partial "blog/md.html" (dict "page" . "head" $head "body" (partial "blog/md-list.html" (dict "from" $here.dir "pages" .RegularPages.ByDate.Reverse))) -}}
