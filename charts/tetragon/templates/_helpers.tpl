{{/*
Expand the name of the chart.
*/}}
{{- define "tetragon.name" -}}
{{- .Chart.Name | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "tetragon.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := include "tetragon.name" . }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "tetragon.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "tetragon.selectorLabels" -}}
app.kubernetes.io/name: {{ include "tetragon.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "tetragon.labels" -}}
helm.sh/chart: {{ include "tetragon.chart" . }}
{{ include "tetragon.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Annotations placed on the TracingPolicy resources. The CRDs they are instances
of are created by the Tetragon operator of the same release, so Argo CD must
neither dry-run them before the CRD exists nor apply them before the operator
is up.
*/}}
{{/*
The enforcing form of an observation policy spec, as YAML.

Every selector stops only reporting (Post) and SIGKILLs the process instead.
On BPF LSM hooks the call first fails with EPERM, so the operation never
completes. Syscall kprobes (`syscall` defaults to true) get the same Override
only with syscallOverride: it needs the kernel's bpf_override_return helper
(CONFIG_BPF_KPROBE_OVERRIDE), and Tetragon refuses to load the whole policy
without it. A SIGKILL alone is only delivered on the way back to user space,
after the hooked call has run: the process dies, but the operation it asked
for may still have happened. A hook without selectors gets one that matches
everything.

Takes a dict: spec, syscallOverride.
*/}}
{{- define "tetragon.enforcingSpec" -}}
{{- $spec := deepCopy .spec }}
{{- $syscallOverride := .syscallOverride }}
{{- range $section := list "kprobes" "tracepoints" "uprobes" "lsmhooks" }}
{{- range $hook := (get $spec $section | default list) }}
{{- $overridable := or (eq $section "lsmhooks") (and $syscallOverride (eq $section "kprobes") (ne (toString (get $hook "syscall")) "false")) }}
{{- $selectors := get $hook "selectors" | default (list dict) }}
{{- range $selector := $selectors }}
{{- $actions := list }}
{{- range $action := (get $selector "matchActions" | default list) }}
{{- if ne $action.action "Post" }}
{{- $actions = append $actions $action }}
{{- end }}
{{- end }}
{{- if $overridable }}
{{- $actions = append $actions (dict "action" "Override" "argError" -1) }}
{{- end }}
{{- $actions = append $actions (dict "action" "Sigkill") }}
{{- $_ := set $selector "matchActions" $actions }}
{{- end }}
{{- $_ := set $hook "selectors" $selectors }}
{{- end }}
{{- end }}
{{- toYaml $spec }}
{{- end -}}

{{- define "tetragon.tracingPolicyAnnotations" -}}
{{- if (.Values.global).enableArgocdAnnotations -}}
annotations:
  argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
  argocd.argoproj.io/sync-wave: {{ (.Values.global).argocdSyncWave | default "1" | quote }}
{{- end -}}
{{- end -}}
