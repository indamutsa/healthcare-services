{{/*
Expand the name of the chart.
*/}}
{{- define "knative-serving.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "knative-serving.fullname" -}}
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
{{- define "knative-serving.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "knative-serving.labels" -}}
helm.sh/chart: {{ include "knative-serving.chart" . }}
{{ include "knative-serving.selectorLabels" . }}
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
{{- define "knative-serving.selectorLabels" -}}
app.kubernetes.io/name: {{ include "knative-serving.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "knative-serving.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "knative-serving.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create namespace name
*/}}
{{- define "knative-serving.namespace" -}}
{{- default .Values.global.namespace .Release.Namespace }}
{{- end }}

{{/*
Controller image
*/}}
{{- define "knative-serving.controller.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.controller.image.repository -}}
{{- $tag := .Values.controller.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Activator image
*/}}
{{- define "knative-serving.activator.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.activator.image.repository -}}
{{- $tag := .Values.activator.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Autoscaler image
*/}}
{{- define "knative-serving.autoscaler.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.autoscaler.image.repository -}}
{{- $tag := .Values.autoscaler.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Webhook image
*/}}
{{- define "knative-serving.webhook.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.webhook.image.repository -}}
{{- $tag := .Values.webhook.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Istio gateway namespace
*/}}
{{- define "knative-serving.istio.gateway.namespace" -}}
{{- if .Values.istio.gateways.ingress.namespace -}}
{{- .Values.istio.gateways.ingress.namespace -}}
{{- else -}}
{{- .Values.istio.namespace -}}
{{- end }}
{{- end }}

{{/*
Istio local gateway namespace
*/}}
{{- define "knative-serving.istio.localGateway.namespace" -}}
{{- if .Values.istio.gateways.local.namespace -}}
{{- .Values.istio.gateways.local.namespace -}}
{{- else -}}
{{- .Values.istio.namespace -}}
{{- end }}
{{- end }}

{{/*
Domain template
*/}}
{{- define "knative-serving.domainTemplate" -}}
{{- if .Values.knative.serving.domain.template -}}
{{- .Values.knative.serving.domain.template -}}
{{- else -}}
{{- .Values.knative.serving.domain.defaultDomain -}}
{{- end }}
{{- end }}

{{/*
Ingress provider
*/}}
{{- define "knative-serving.ingressProvider" -}}
{{- .Values.knative.serving.networking.ingressProvider -}}
{{- end }}

{{/*
Auto TLS enabled
*/}}
{{- define "knative-serving.autoTLS" -}}
{{- if and .Values.knative.serving.networking.autoTLS .Values.certManager.enabled }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Scale to zero enabled
*/}}
{{- define "knative-serving.scaleToZero" -}}
{{- .Values.knative.serving.autoscaler.enableScaleToZero -}}
{{- end }}

{{/*
HTTP protocol
*/}}
{{- define "knative-serving.httpProtocol" -}}
{{- .Values.knative.serving.networking.httpProtocol -}}
{{- end }}

{{/*
Cert manager enabled
*/}}
{{- define "knative-serving.certManager.enabled" -}}
{{- if and .Values.certManager.enabled .Values.knative.serving.networking.autoTLS }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Monitoring enabled
*/}}
{{- define "knative-serving.monitoring.enabled" -}}
{{- if and .Values.monitoring.prometheus.enabled .Values.monitoring.prometheus.serviceMonitor.enabled }}
{{- true }}
{{- end }}
{{- end }}

{{/*
OpenTelemetry enabled
*/}}
{{- define "knative-serving.openTelemetry.enabled" -}}
{{- if and .Values.monitoring.openTelemetry.enabled .Values.monitoring.openTelemetry.endpoint }}
{{- true }}
{{- end }}
{{- end }}