{{/*
Expand the name of the chart.
*/}}
{{- define "kserve.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "kserve.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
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
{{- define "kserve.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "kserve.labels" -}}
helm.sh/chart: {{ include "kserve.chart" . }}
{{ include "kserve.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- if .Values.global.labels }}
{{ toYaml .Values.global.labels }}
{{- end }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "kserve.selectorLabels" -}}
app.kubernetes.io/name: {{ include "kserve.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "kserve.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "kserve.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create namespace name
*/}}
{{- define "kserve.namespace" -}}
{{- default .Values.global.namespace .Release.Namespace }}
{{- end }}

{{/*
KServe controller image
*/}}
{{- define "kserve.controller.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.kserve.controller.image.repository -}}
{{- $tag := .Values.kserve.controller.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
KServe webhook image
*/}}
{{- define "kserve.webhook.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.kserve.webhook.image.repository -}}
{{- $tag := .Values.kserve.webhook.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
KServe router image
*/}}
{{- define "kserve.router.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.kserve.router.image.repository -}}
{{- $tag := .Values.kserve.router.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Storage secret name
*/}}
{{- define "kserve.storage.secretName" -}}
{{- if .Values.storage.existingSecret }}
{{- .Values.storage.existingSecret }}
{{- else }}
{{- printf "storage-secret" }}
{{- end }}
{{- end }}

{{/*
Runtime image helper
*/}}
{{- define "kserve.runtime.image" -}}
{{- $runtime := index .Values.runtimes .name -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := $runtime.image -}}
{{- $tag := $runtime.version | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Istio gateway namespace
*/}}
{{- define "kserve.istio.gateway.namespace" -}}
{{- if .Values.istio.gateway.namespace -}}
{{- .Values.istio.gateway.namespace -}}
{{- else -}}
{{- .Values.istio.namespace -}}
{{- end }}
{{- end }}

{{/*
Istio local gateway namespace
*/}}
{{- define "kserve.istio.localGateway.namespace" -}}
{{- if .Values.istio.localGateway.namespace -}}
{{- .Values.istio.localGateway.namespace -}}
{{- else -}}
{{- .Values.istio.namespace -}}
{{- end }}
{{- end }}

{{/*
Argo Rollouts namespace
*/}}
{{- define "kserve.argoRollouts.namespace" -}}
{{- default .Values.global.namespace .Values.argoRollouts.namespace }}
{{- end }}

{{/*
Cert manager enabled
*/}}
{{- define "kserve.certManager.enabled" -}}
{{- if and (.Values.cert-manager.enabled) (not .Values.kserve.webhook.certificate.existingSecret) }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Create prometheus monitoring enabled
*/}}
{{- define "kserve.monitoring.enabled" -}}
{{- if and .Values.monitoring.prometheus.enabled .Values.monitoring.prometheus.serviceMonitor.enabled }}
{{- true }}
{{- end }}
{{- end }}