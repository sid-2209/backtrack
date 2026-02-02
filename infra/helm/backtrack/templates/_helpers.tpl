{{/*
Expand the name of the chart.
*/}}
{{- define "backtrack.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
*/}}
{{- define "backtrack.fullname" -}}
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
{{- define "backtrack.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "backtrack.labels" -}}
helm.sh/chart: {{ include "backtrack.chart" . }}
{{ include "backtrack.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- with .Values.commonLabels }}
{{ toYaml . }}
{{- end }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "backtrack.selectorLabels" -}}
app.kubernetes.io/name: {{ include "backtrack.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "backtrack.serviceAccountName" -}}
{{- if .Values.security.serviceAccount.create }}
{{- default (include "backtrack.fullname" .) .Values.security.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.security.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
PostgreSQL host
*/}}
{{- define "backtrack.postgresql.host" -}}
{{- if .Values.postgresql.enabled }}
{{- printf "%s-postgresql" (include "backtrack.fullname" .) }}
{{- else }}
{{- .Values.externalPostgresql.host }}
{{- end }}
{{- end }}

{{/*
PostgreSQL port
*/}}
{{- define "backtrack.postgresql.port" -}}
{{- if .Values.postgresql.enabled }}
{{- 5432 }}
{{- else }}
{{- .Values.externalPostgresql.port }}
{{- end }}
{{- end }}

{{/*
PostgreSQL database URL
*/}}
{{- define "backtrack.postgresql.url" -}}
postgresql://{{ .Values.postgresql.auth.username }}:$(DB_PASSWORD)@{{ include "backtrack.postgresql.host" . }}:{{ include "backtrack.postgresql.port" . }}/{{ .Values.postgresql.auth.database }}
{{- end }}

{{/*
Redis host
*/}}
{{- define "backtrack.redis.host" -}}
{{- if .Values.redis.enabled }}
{{- printf "%s-redis-master" (include "backtrack.fullname" .) }}
{{- else }}
{{- .Values.externalRedis.host }}
{{- end }}
{{- end }}

{{/*
Redis port
*/}}
{{- define "backtrack.redis.port" -}}
{{- if .Values.redis.enabled }}
{{- 6379 }}
{{- else }}
{{- .Values.externalRedis.port }}
{{- end }}
{{- end }}

{{/*
Redis URL
*/}}
{{- define "backtrack.redis.url" -}}
redis://:$(REDIS_PASSWORD)@{{ include "backtrack.redis.host" . }}:{{ include "backtrack.redis.port" . }}/0
{{- end }}

{{/*
Neo4j host
*/}}
{{- define "backtrack.neo4j.host" -}}
{{- if .Values.neo4j.enabled }}
{{- printf "%s-neo4j" (include "backtrack.fullname" .) }}
{{- else }}
{{- .Values.externalNeo4j.host }}
{{- end }}
{{- end }}

{{/*
Neo4j bolt URI
*/}}
{{- define "backtrack.neo4j.uri" -}}
bolt://{{ include "backtrack.neo4j.host" . }}:7687
{{- end }}

{{/*
MinIO/S3 endpoint
*/}}
{{- define "backtrack.objectStorage.endpoint" -}}
{{- if eq .Values.objectStorage.type "minio" }}
{{- printf "%s-minio:9000" (include "backtrack.fullname" .) }}
{{- else if eq .Values.objectStorage.type "s3" }}
{{- .Values.objectStorage.s3.endpoint | default "s3.amazonaws.com" }}
{{- else }}
{{- "storage.googleapis.com" }}
{{- end }}
{{- end }}

{{/*
Generate secrets
*/}}
{{- define "backtrack.generateSecret" -}}
{{- randAlphaNum 32 }}
{{- end }}

{{/*
Image tag
*/}}
{{- define "backtrack.imageTag" -}}
{{- .Values.image.tag | default .Chart.AppVersion }}
{{- end }}
