{{/*
Expand the name of the chart.
*/}}
{{- define "argo-rollouts.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "argo-rollouts.fullname" -}}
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
{{- define "argo-rollouts.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "argo-rollouts.labels" -}}
helm.sh/chart: {{ include "argo-rollouts.chart" . }}
{{ include "argo-rollouts.selectorLabels" . }}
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
{{- define "argo-rollouts.selectorLabels" -}}
app.kubernetes.io/name: {{ include "argo-rollouts.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "argo-rollouts.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "argo-rollouts.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Create namespace name
*/}}
{{- define "argo-rollouts.namespace" -}}
{{- default .Values.global.namespace .Release.Namespace }}
{{- end }}

{{/*
Controller image
*/}}
{{- define "argo-rollouts.controller.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.argoRollouts.controller.image.repository -}}
{{- $tag := .Values.argoRollouts.controller.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
Dashboard image
*/}}
{{- define "argo-rollouts.dashboard.image" -}}
{{- $registry := .Values.global.imageRegistry -}}
{{- $repository := .Values.argoRollouts.dashboard.image.repository -}}
{{- $tag := .Values.argoRollouts.dashboard.image.tag | default .Chart.AppVersion -}}
{{- if .Values.global.imageRegistry -}}
{{- printf "%s/%s:%s" $registry $repository $tag -}}
{{- else -}}
{{- printf "%s:%s" $repository $tag -}}
{{- end }}
{{- end }}

{{/*
KServe namespace
*/}}
{{- define "argo-rollouts.kserve.namespace" -}}
{{- default .Values.kserve.namespace .Values.global.namespace }}
{{- end }}

{{/*
KServe service account
*/}}
{{- define "argo-rollouts.kserve.serviceAccount" -}}
{{- .Values.kserve.serviceAccount | default "kserve-controller" }}
{{- end }}

{{/*
Istio namespace
*/}}
{{- define "argo-rollouts.istio.namespace" -}}
{{- .Values.istio.namespace -}}
{{- end }}

{{/*
Istio gateway namespace
*/}}
{{- define "argo-rollouts.istio.gateway.namespace" -}}
{{- if .Values.istio.gateway.namespace -}}
{{- .Values.istio.gateway.namespace -}}
{{- else -}}
{{- .Values.istio.namespace -}}
{{- end }}
{{- end }}

{{/*
Model serving canary service
*/}}
{{- define "argo-rollouts.modelServing.canaryService" -}}
{{- .Values.rolloutStrategies.canary.modelServing.canaryService | default "model-serving-canary" }}
{{- end }}

{{/*
Model serving stable service
*/}}
{{- define "argo-rollouts.modelServing.stableService" -}}
{{- .Values.rolloutStrategies.canary.modelServing.stableService | default "model-serving-stable" }}
{{- end }}

{{/*
ML pipeline active service
*/}}
{{- define "argo-rollouts.mlPipeline.activeService" -}}
{{- .Values.rolloutStrategies.blueGreen.mlPipeline.activeService | default "ml-pipeline-active" }}
{{- end }}

{{/*
ML pipeline preview service
*/}}
{{- define "argo-rollouts.mlPipeline.previewService" -}}
{{- .Values.rolloutStrategies.blueGreen.mlPipeline.previewService | default "ml-pipeline-preview" }}
{{- end }}

{{/*
Prometheus address
*/}}
{{- define "argo-rollouts.prometheus.address" -}}
{{- .Values.analysisTemplates.modelPerformance.prometheus.address | default "http://prometheus-service.monitoring.svc.cluster.local:9090" }}
{{- end }}

{{/*
Analysis templates enabled
*/}}
{{- define "argo-rollouts.analysisTemplates.enabled" -}}
{{- .Values.analysisTemplates.enabled -}}
{{- end }}

{{/*
Model serving canary enabled
*/}}
{{- define "argo-rollouts.canary.modelServing.enabled" -}}
{{- .Values.rolloutStrategies.canary.modelServing.enabled -}}
{{- end }}

{{/*
ML pipeline blue-green enabled
*/}}
{{- define "argo-rollouts.blueGreen.mlPipeline.enabled" -}}
{{- .Values.rolloutStrategies.blueGreen.mlPipeline.enabled -}}
{{- end }}

{{/*
KServe integration enabled
*/}}
{{- define "argo-rollouts.kserve.enabled" -}}
{{- .Values.kserve.enabled -}}
{{- end }}

{{/*
Istio integration enabled
*/}}
{{- define "argo-rollouts.istio.enabled" -}}
{{- .Values.istio.enabled -}}
{{- end }}

{{/*
Monitoring enabled
*/}}
{{- define "argo-rollouts.monitoring.enabled" -}}
{{- if and .Values.monitoring.prometheus.enabled .Values.monitoring.prometheus.serviceMonitor.enabled }}
{{- true }}
{{- end }}
{{- end }}

{{/*
Dashboard enabled
*/}}
{{- define "argo-rollouts.dashboard.enabled" -}}
{{- .Values.argoRollouts.dashboard.enabled -}}
{{- end }}

{{/*
Notifications enabled
*/}}
{{- define "argo-rollouts.notifications.enabled" -}}
{{- .Values.monitoring.notifications.enabled -}}
{{- end }}

{{/*
Install CRDs
*/}}
{{- define "argo-rollouts.installCRDs" -}}
{{- .Values.cluster.installCRDs -}}
{{- end }}

{{/*
Create RBAC
*/}}
{{- define "argo-rollouts.createRBAC" -}}
{{- .Values.cluster.createRBAC -}}
{{- end }}

{{/*
Create service accounts
*/}}
{{- define "argo-rollouts.createServiceAccounts" -}}
{{- .Values.cluster.createServiceAccounts -}}
{{- end }}