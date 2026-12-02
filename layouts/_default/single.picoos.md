{{- $head := slice -}}
{{- with .Description }}{{ $head = $head | append (plainify .) }}{{ end -}}
{{- range partial "blog/md-meta.html" . }}{{ $head = $head | append . }}{{ end -}}
{{- $head = $head | append "---" -}}
{{- partial "blog/md.html" (dict "page" . "head" $head "body" (partial "picoos/body.html" .)) -}}
