# tetragon

![Version: 0.1.12](https://img.shields.io/badge/Version-0.1.12-informational?style=flat-square) ![Type: application](https://img.shields.io/badge/Type-application-informational?style=flat-square) ![AppVersion: 1.8.0](https://img.shields.io/badge/AppVersion-1.8.0-informational?style=flat-square)

## Prerequisites

- Helm v3
- A cluster with eBPF support for the Tetragon agent

## Requirements

| Repository | Name | Version |
|------------|------|---------|
| https://helm.cilium.io/ | tetragon | 1.8.0 |

## Maintainers

| Name | Email | Url |
| ---- | ------ | --- |
| hamzatalbi | <hamzatalbi831@gmail.com> | <https://github.com/TalbiHamza> |

## Description

Tetragon runtime security packaged for the Edixos Kubernetes Platform. Wraps the upstream Cilium Tetragon chart, which deploys the eBPF agent DaemonSet and the operator that owns the TracingPolicy CRDs, and adds the EKP extensions: file-backed TracingPolicy bundles split into observation and enforcement, Prometheus or VictoriaMetrics alerting rules and a Grafana dashboard. The baseline is observation-only; enforcement is opt-in per policy and per namespace. All upstream settings are available under the tetragon values key.

## Source Code

* <https://github.com/cilium/tetragon>
* <https://github.com/cilium/tetragon/tree/main/install/kubernetes/tetragon>

## Values

| Key | Type | Default | Description |
|-----|------|---------|-------------|
| global.argocdSyncWave | string | `"1"` | Argo CD sync wave placed on the TracingPolicy resources. The Tetragon operator creates the CRDs those resources need, so they must be applied after the operator Deployment of the same release is healthy |
| global.enableArgocdAnnotations | bool | `false` | Annotate the platform extension resources with Argo CD sync options, so Argo CD does not dry-run the TracingPolicy resources against CRDs that the Tetragon operator has not created yet |
| prometheus.enabled | bool | `false` | Enables Prometheus Operator monitoring resources |
| prometheus.grafanaDashboard.enabled | bool | `true` | Add grafana dashboard as a configmap |
| prometheus.grafanaDashboard.label | object | `{"grafana_dashboard":"1"}` | Label to apply to the config map. Used by the Grafana sidecar to automatically install the dashboard |
| prometheus.rules.enabled | bool | `true` | Enables prometheus operator rules |
| prometheus.rules.labels | object | `{"prometheus":"prometheus-operator-prometheus"}` | Labels to affect to the Prometheus Rules |
| tetragon.affinity | object | `{}` |  |
| tetragon.certgen | object | `{"affinity":{},"annotations":{"cronJob":{},"job":{}},"cronJob":{"failedJobsHistoryLimit":1,"successfulJobsHistoryLimit":1},"generateCA":true,"hostUsers":true,"image":{"override":null,"pullPolicy":"IfNotPresent","repository":"quay.io/cilium/certgen","tag":"v0.4.13"},"nodeSelector":{},"podLabels":{},"resources":{},"tolerations":[],"ttlSecondsAfterFinished":1800}` | cilium-certgen settings used by tetragon.grpc.tls.auto.method=cronJob. Mirrors the same block in cilium/cilium so operators familiar with the hubble TLS workflow find consistent knobs. |
| tetragon.certgen.affinity | object | `{}` | Affinity for certgen pods. |
| tetragon.certgen.annotations | object | `{"cronJob":{},"job":{}}` | Annotations applied to certgen Job/CronJob objects. |
| tetragon.certgen.cronJob.failedJobsHistoryLimit | int | `1` | Number of failed CronJob runs to retain. |
| tetragon.certgen.cronJob.successfulJobsHistoryLimit | int | `1` | Number of successful CronJob runs to retain. |
| tetragon.certgen.generateCA | bool | `true` | Whether the certgen invocation should generate a CA when one isn't found in the configured CA Secret. |
| tetragon.certgen.hostUsers | bool | `true` | Run the certgen pods in the host user namespace. certgen needs no host access, set to false to run it in a user namespace. Requires Kubernetes 1.33 or later. |
| tetragon.certgen.nodeSelector | object | `{}` | Node selector for certgen pods. |
| tetragon.certgen.podLabels | object | `{}` | Pod labels added to certgen pods. |
| tetragon.certgen.resources | object | `{}` | Resource requests/limits for the certgen container. |
| tetragon.certgen.tolerations | list | `[]` | Tolerations for certgen pods. |
| tetragon.certgen.ttlSecondsAfterFinished | int | `1800` | TTL applied to the bootstrap Job once it completes. |
| tetragon.crds.installMethod | string | `"operator"` | Method for installing CRDs. Supported values are: "operator", "helm" and "none". The "operator" method allows for fine-grained control over which CRDs are installed and by default doesn't perform CRD downgrades. These can be configured in tetragonOperator section. The "helm" method always installs all CRDs for the chart version. |
| tetragon.daemonSetAnnotations | object | `{}` |  |
| tetragon.daemonSetLabelsOverride | object | `{}` |  |
| tetragon.dnsPolicy | string | `"Default"` | DNS policy for Tetragon pods.  https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/#pod-s-dns-policy |
| tetragon.enabled | bool | `true` |  |
| tetragon.export | object | `{"filenames":["tetragon.log"],"mode":"stdout","resources":{"limits":{"memory":"128Mi"},"requests":{"cpu":"25m","memory":"64Mi"}},"securityContext":{},"stdout":{"argsOverride":[],"commandOverride":[],"enabledArgs":true,"enabledCommand":true,"envFromSecrets":[],"extraEnv":[],"extraEnvFrom":[],"extraVolumeMounts":[],"image":{"override":null,"repository":"quay.io/cilium/hubble-export-stdout","tag":"v1.1.1"}}}` | Tetragon events export settings |
| tetragon.export.resources | object | `{"limits":{"memory":"128Mi"},"requests":{"cpu":"25m","memory":"64Mi"}}` | Resources of the export-stdout sidecar. It only tails the JSON export file and writes it to stdout, where the cluster log collector picks it up. |
| tetragon.export.stdout.envFromSecrets | list | `[]` | A simplified way to add secret references to envFrom. Can be specified either as a string (just the secret name) or as an object with additional parameters. Example: envFromSecrets:   - my-simple-secret   - name: my-optional-secret     optional: true |
| tetragon.export.stdout.extraEnv | list | `[]` | Extra environment variables to add to the export-stdout container. Example: extraEnv:   - name: FOO     value: bar   - name: SECRET_KEY     valueFrom:       secretKeyRef:         name: my-secret         key: secret-key |
| tetragon.export.stdout.extraEnvFrom | list | `[]` | Extra envFrom sources to add to the export-stdout container. This allows adding any type of envFrom source (configMapRef, secretRef, etc.). Example: extraEnvFrom:   - configMapRef:       name: my-config-map   - secretRef:       name: my-secret       optional: true |
| tetragon.exportDirectory | string | `"/var/log/tetragon"` | Directory to put Tetragon JSON export files. |
| tetragon.extraConfigmapMounts | list | `[]` |  |
| tetragon.extraHostPathMounts | list | `[]` |  |
| tetragon.extraVolumes | list | `[]` |  |
| tetragon.hostNetwork | bool | `true` | Configures whether Tetragon pods run on the host network.  IMPORTANT: Tetragon must be on the host network for the process visibility to function properly. |
| tetragon.imagePullPolicy | string | `"IfNotPresent"` |  |
| tetragon.imagePullSecrets | list | `[]` |  |
| tetragon.nodeSelector | object | `{}` |  |
| tetragon.podAnnotations | object | `{}` |  |
| tetragon.podLabels | object | `{}` |  |
| tetragon.podLabelsOverride | object | `{}` |  |
| tetragon.podSecurityContext | object | `{}` |  |
| tetragon.priorityClassName | string | `"system-node-critical"` | Priority class of the Tetragon agent DaemonSet. The agent is a node local security sensor: while it is not running the node reports nothing, so it is scheduled in the same tier as the CNI. |
| tetragon.rthooks | object | `{"annotations":{},"enabled":false,"exportLogs":{"enabled":true,"resources":{}},"extraHookArgs":{},"extraLabels":{},"extraVolumeMounts":[],"failAllowNamespaces":"","failAllowNamespacesRegex":[],"image":{"override":null,"repository":"quay.io/cilium/tetragon-rthooks","tag":"v0.9"},"installDir":"/opt/tetragon","interface":"","nameOverride":"","nriHook":{"nriSocket":"/var/run/nri/nri.sock"},"ociHooks":{"hooksPath":"/usr/share/containers/oci/hooks.d"},"podAnnotations":{},"podSecurityContext":{},"priorityClassName":"","resources":{},"serviceAccount":{"name":""}}` | Method for installing Tetagon rthooks (tetragon-rthooks) daemonset The tetragon-rthooks daemonset is responsible for installing run-time hooks on the host. See: https://tetragon.io/docs/concepts/runtime-hooks |
| tetragon.rthooks.annotations | object | `{}` | Annotations for the Tetragon rthooks daemonset |
| tetragon.rthooks.enabled | bool | `false` | Enable the Tetragon rthooks daemonset |
| tetragon.rthooks.exportLogs | object | `{"enabled":true,"resources":{}}` | exportLogs sidecar: tail the hook log file and stream it to stdout. Uses the same image as the rthooks container. |
| tetragon.rthooks.exportLogs.enabled | bool | `true` | Enable the exportLogs sidecar container. |
| tetragon.rthooks.exportLogs.resources | object | `{}` | resources for the exportLogs sidecar. |
| tetragon.rthooks.extraHookArgs | object | `{}` | extra args to pass to tetragon-oci-hook |
| tetragon.rthooks.extraLabels | object | `{}` | Extra labels for the Tetrargon rthooks daemonset |
| tetragon.rthooks.extraVolumeMounts | list | `[]` | Extra volume mounts to add to the oci-hook-setup init container |
| tetragon.rthooks.failAllowNamespaces | string | `""` | Comma-separated list of namespaces to allow Pod creation for, in case tetragon-oci-hook fails to reach Tetragon agent. The namespace Tetragon is deployed in is always added as an exception and must not be added again. |
| tetragon.rthooks.failAllowNamespacesRegex | list | `[]` | List of RE2 regex patterns for namespaces to allow Pod creation for, in case tetragon-oci-hook fails to reach Tetragon agent. Patterns perform substring matching by default; use ^ and $ anchors for full-string matching (e.g. '^kube-.*$' matches only namespaces starting with 'kube-'). Can be combined with failAllowNamespaces. Ignored if extraHookArgs sets fail-cel-expr. Example: ["^acme-.*$", "^dev-.*$"] |
| tetragon.rthooks.image | object | `{"override":null,"repository":"quay.io/cilium/tetragon-rthooks","tag":"v0.9"}` | image for the Tetragon rthooks pod |
| tetragon.rthooks.installDir | string | `"/opt/tetragon"` | installDir is the host location where the tetragon-oci-hook binary will be installed |
| tetragon.rthooks.interface | string | `""` | Method to use for installing  rthooks. Values:     "oci-hooks":       Add an apppriate file to "/usr/share/containers/oci/hooks.d". Use this with CRI-O.       See https://github.com/containers/common/blob/main/pkg/hooks/docs/oci-hooks.5.md       for more details.       Specific configuration for this interface can be found under "ociHooks".     "nri-hook":      Install the hook via NRI. Use this with containerd. Requires NRI being enabled.      see: https://github.com/containerd/containerd/blob/main/docs/NRI.md.      Specific configuration for this interface can be found under "nriHook".  |
| tetragon.rthooks.nameOverride | string | `""` | tetragon-rthooks name override |
| tetragon.rthooks.nriHook | object | `{"nriSocket":"/var/run/nri/nri.sock"}` | configuration for the "nri-hook" interface |
| tetragon.rthooks.nriHook.nriSocket | string | `"/var/run/nri/nri.sock"` | path to NRI socket |
| tetragon.rthooks.ociHooks | object | `{"hooksPath":"/usr/share/containers/oci/hooks.d"}` | configuration for "oci-hooks" interface |
| tetragon.rthooks.ociHooks.hooksPath | string | `"/usr/share/containers/oci/hooks.d"` | directory to install .json file for running the hook |
| tetragon.rthooks.podAnnotations | object | `{}` | Pod annotations for the Tetrargon rthooks pod |
| tetragon.rthooks.podSecurityContext | object | `{}` | security context for the Tetrargon rthooks pod |
| tetragon.rthooks.priorityClassName | string | `""` | priorityClassName for the Tetrargon rthooks pod |
| tetragon.rthooks.resources | object | `{}` | resources for the the oci-hook-setup init container |
| tetragon.rthooks.serviceAccount | object | `{"name":""}` | rthooks service account. |
| tetragon.selectorLabelsOverride | object | `{}` |  |
| tetragon.serviceAccount.annotations | object | `{}` |  |
| tetragon.serviceAccount.create | bool | `true` |  |
| tetragon.serviceAccount.name | string | `""` |  |
| tetragon.serviceAnnotations | object | `{}` |  |
| tetragon.serviceLabels | object | `{}` |  |
| tetragon.serviceLabelsOverride | object | `{}` |  |
| tetragon.tetragon.argsOverride | list | `[]` | Override the arguments. For advanced users only. |
| tetragon.tetragon.btf | string | `""` |  |
| tetragon.tetragon.cgidmap | object | `{"enabled":false}` | Enabling cgidmap instructs the Tetragon agent to use cgroup ids (instead of cgroup names) for pod association. This feature depends on cri being enabled. |
| tetragon.tetragon.clusterName | string | `""` | Name of the cluster where Tetragon is installed. Tetragon uses this value to set the cluster_name field in GetEventsResponse messages. |
| tetragon.tetragon.commandOverride | list | `[]` | Override the command. For advanced users only. |
| tetragon.tetragon.cri | object | `{"enabled":false,"socketHostPath":""}` | Configure tetragon pod so that it can contact the CRI running on the host |
| tetragon.tetragon.cri.socketHostPath | string | `""` | path of the CRI socket on the host. This will typically be "/run/containerd/containerd.sock" for containerd or "/var/run/crio/crio.sock"  for crio. |
| tetragon.tetragon.debug | bool | `false` | If you want to run Tetragon in debug mode change this value to true |
| tetragon.tetragon.deletedPodCacheSize | int | `1024` | Tetragon keeps recently deleted pod/container mappings in an LRU cache to resolve pod metadata for late-arriving events. |
| tetragon.tetragon.enableK8sAPI | bool | `true` | Access Kubernetes API to associate Tetragon events with Kubernetes pods. |
| tetragon.tetragon.enableKeepSensorsOnExit | bool | `false` | Persistent enforcement to allow the enforcement policy to continue running even when its Tetragon process is gone. |
| tetragon.tetragon.enableMsgHandlingLatency | bool | `false` | Enable latency monitoring in message handling |
| tetragon.tetragon.enablePolicyFilter | bool | `true` | Enable policy filter. This is required for K8s namespace and pod-label filtering. |
| tetragon.tetragon.enablePolicyFilterCgroupMap | bool | `false` | Enable policy filter cgroup map. |
| tetragon.tetragon.enablePolicyFilterDebug | bool | `false` | Enable policy filter debug messages. |
| tetragon.tetragon.enableProcessCred | bool | `true` | Enable Capabilities visibility in exec and kprobe events. Enabled by default here: without it an exec event does not say whether the process holds CAP_SYS_ADMIN, which is most of what makes the event useful for runtime security. |
| tetragon.tetragon.enableProcessNs | bool | `true` | Enable Namespaces visibility in exec and kprobe events. Enabled by default here so events carry the namespaces of the process, which is how a container escape becomes visible. |
| tetragon.tetragon.enabled | bool | `true` |  |
| tetragon.tetragon.eventCacheRetries | int | `15` | Configure the number of retries in tetragon's event cache. |
| tetragon.tetragon.eventCacheRetryDelay | int | `2` | Configure the delay (in seconds) between retires in tetragon's event cache. |
| tetragon.tetragon.exportAllowList | string | `"{\"event_set\":[\"PROCESS_EXEC\", \"PROCESS_EXIT\", \"PROCESS_KPROBE\", \"PROCESS_UPROBE\", \"PROCESS_TRACEPOINT\", \"PROCESS_LSM\"]}"` | Allowlist for JSON export. For example, to export only process_connect events from the default namespace:  exportAllowList: |   {"namespace":["default"],"event_set":["PROCESS_EXEC"]} |
| tetragon.tetragon.exportDenyList | string | `"{\"health_check\":true}\n{\"namespace\":[\"\", \"cilium\", \"kube-system\"]}"` | Denylist for JSON export **(for file sinks only; does not filter gRPC output)**. For example, to exclude exec events that look similar to Kubernetes health checks and all the events from kube-system namespace and the host:  exportDenyList: |   {"health_check":true}   {"namespace":["kube-system",""]}  |
| tetragon.tetragon.exportFileCompress | bool | `false` | Compress rotated JSON export files. |
| tetragon.tetragon.exportFileMaxBackups | int | `5` | Number of rotated files to retain. |
| tetragon.tetragon.exportFileMaxSizeMB | int | `10` | Size in megabytes at which to rotate JSON export files. |
| tetragon.tetragon.exportFilePerm | string | `"600"` | JSON export file permissions as a string. Typically it's either "600" (to restrict access to owner) or "640"/"644" (to allow read access by logs collector or another agent). |
| tetragon.tetragon.exportFilename | string | `"tetragon.log"` | JSON export filename. Set it to an empty string to disable JSON export altogether. |
| tetragon.tetragon.exportRateLimit | int | `-1` | Rate-limit event export (events per minute). Must be a plain integer: -1 disables rate limiting and exports all events (default), 0 disables JSON export entirely, and a positive integer limits export to that many events per minute. Invalid (non-integer) values fall back to -1 and log a warning. |
| tetragon.tetragon.extraArgs | object | `{}` |  |
| tetragon.tetragon.extraEnv | list | `[]` |  |
| tetragon.tetragon.extraVolumeMounts | list | `[]` |  |
| tetragon.tetragon.fieldFilters | string | `""` | Filters to include or exclude fields from Tetragon events. Without any filters, all fields are included by default. The presence of at least one inclusion filter implies default-exclude (i.e. any fields that don't match an inclusion filter will be excluded). Field paths are expressed using dot notation like "a.b.c" and multiple field paths can be separated by commas like "a.b.c,d,e.f". An optional "event_set" may be specified to apply the field filter to a specific set of events.  For example, to exclude the "parent" field from all events and include the "process" field in PROCESS_KPROBE events while excluding all others:  fieldFilters: |   {"fields": "parent", "action": "EXCLUDE"}   {"event_set": ["PROCESS_KPROBE"], "fields": "process", "action": "INCLUDE"}  |
| tetragon.tetragon.gops.address | string | `"localhost"` | The address at which to expose gops. |
| tetragon.tetragon.gops.enabled | bool | `false` | Whether to enable exposing gops server. |
| tetragon.tetragon.gops.port | int | `8118` | The port at which to expose gops. |
| tetragon.tetragon.grpc.address | string | `"unix:///var/run/tetragon/tetragon.sock"` | The address at which to expose gRPC. Examples: localhost:54321, unix:///var/run/tetragon/tetragon.sock WARNING: Exposing gRPC on a TCP socket without TLS client verification exposes Tetragon to unprivileged users on the host or with network access. |
| tetragon.tetragon.grpc.enabled | bool | `true` | Whether to enable exposing Tetragon gRPC. |
| tetragon.tetragon.grpc.tls | object | `{"auto":{"certManagerIssuerRef":{},"certValidityDuration":365,"enabled":true,"method":"helm","schedule":"0 0 1 */4 *"},"ca":{"cert":"","certValidityDuration":1095,"key":""},"enabled":false,"requireClientCert":false,"server":{"existingSecret":"","extraDnsNames":[],"extraIpAddresses":[]}}` | gRPC TLS / mTLS configuration for the optional TCP listener (tetragon.grpc.address); the always-on unix-domain listener at /var/run/tetragon/tetragon.sock is unaffected.  The auto-provisioned server cert uses a wildcard SAN over a synthetic DNS domain (*.tetragon-grpc.cilium.io) so a single Secret covers every DaemonSet pod. Clients must override SNI to <any>.tetragon-grpc.cilium.io to validate. See _helpers.tpl `tetragon.grpcTls.domain` for details; add Service-style or per-node identities via server.extraDnsNames / server.extraIpAddresses below. |
| tetragon.tetragon.grpc.tls.auto | object | `{"certManagerIssuerRef":{},"certValidityDuration":365,"enabled":true,"method":"helm","schedule":"0 0 1 */4 *"}` | Configure automatic TLS certificate generation. |
| tetragon.tetragon.grpc.tls.auto.certManagerIssuerRef | object | `{}` | cert-manager IssuerRef used when method=certmanager. [Example] certManagerIssuerRef:   group: cert-manager.io   kind: ClusterIssuer   name: ca-issuer |
| tetragon.tetragon.grpc.tls.auto.certValidityDuration | int | `365` | Generated certificate validity duration in days. Defaults to 365 (1 year). |
| tetragon.tetragon.grpc.tls.auto.enabled | bool | `true` | Auto-generate certificates. When false, you must provide a Secret yourself (see server.existingSecret). |
| tetragon.tetragon.grpc.tls.auto.method | string | `"helm"` | Method used to auto-generate certificates. Supported values: - helm:        Helm renders the cert/key Secret directly. - cronJob:     A Kubernetes CronJob runs cilium-certgen to (re)issue                the cert; a one-shot Job seeds it on install. - certmanager: cert-manager issues and rotates the cert. |
| tetragon.tetragon.grpc.tls.auto.schedule | string | `"0 0 1 */4 *"` | Schedule for certificate regeneration; only honored when method=cronJob. Empty disables the recurring CronJob, leaving only the one-shot bootstrap Job. |
| tetragon.tetragon.grpc.tls.ca | object | `{"cert":"","certValidityDuration":1095,"key":""}` | In-cluster CA used by the helm and cronJob methods. |
| tetragon.tetragon.grpc.tls.ca.cert | string | `""` | base64-encoded PEM CA certificate. When both cert and key are set, helm/cronJob reuse this CA instead of generating a fresh one. |
| tetragon.tetragon.grpc.tls.ca.certValidityDuration | int | `1095` | Validity duration in days for an auto-generated CA. Only used when ca.cert/key are unset. |
| tetragon.tetragon.grpc.tls.ca.key | string | `""` | base64-encoded PEM CA private key. Required when ca.cert is set. |
| tetragon.tetragon.grpc.tls.enabled | bool | `false` | Enable TLS on the TCP gRPC listener. When false, the listener (if any) is plaintext. |
| tetragon.tetragon.grpc.tls.requireClientCert | bool | `false` | Require and verify client certificates (mTLS). When true, the agent rejects TCP gRPC connections that don't present a valid client cert signed by one of the bundled CAs. |
| tetragon.tetragon.grpc.tls.server | object | `{"existingSecret":"","extraDnsNames":[],"extraIpAddresses":[]}` | Server cert configuration. |
| tetragon.tetragon.grpc.tls.server.existingSecret | string | `""` | Use an existing Secret (must contain tls.crt + tls.key, plus ca.crt when requireClientCert is true) instead of provisioning one. Disables all auto-* methods when set. |
| tetragon.tetragon.grpc.tls.server.extraDnsNames | list | `[]` | Extra DNS SANs added to auto-generated certificates. |
| tetragon.tetragon.grpc.tls.server.extraIpAddresses | list | `[]` | Extra IP SANs added to auto-generated certificates. |
| tetragon.tetragon.healthGrpc.enabled | bool | `true` | Whether to enable health gRPC server. |
| tetragon.tetragon.healthGrpc.interval | int | `10` | The interval at which to check the health of the agent. |
| tetragon.tetragon.healthGrpc.port | int | `6789` | The port at which to expose health gRPC. |
| tetragon.tetragon.hostProcPath | string | `"/proc"` | Location of the host proc filesystem in the runtime environment. If the runtime runs in the host, the path is /proc. Exceptions to this are environments like kind, where the runtime itself does not run on the host. |
| tetragon.tetragon.image.override | string | `nil` |  |
| tetragon.tetragon.image.repository | string | `"quay.io/cilium/tetragon"` |  |
| tetragon.tetragon.image.tag | string | `"v1.8.0"` |  |
| tetragon.tetragon.livenessProbe | object | `{}` | Overrides the default livenessProbe for the tetragon container. |
| tetragon.tetragon.nameOverride | string | `""` |  |
| tetragon.tetragon.podAnnotations.enabled | bool | `false` |  |
| tetragon.tetragon.pprof.address | string | `"localhost"` | The address at which to expose pprof. |
| tetragon.tetragon.pprof.enabled | bool | `false` | Whether to enable exposing pprof server. |
| tetragon.tetragon.pprof.port | int | `6060` | The port at which to expose pprof. |
| tetragon.tetragon.processAncestors.enabled | string | `""` | Comma-separated list of process event types to enable ancestors for. Supported event types are: base, kprobe, tracepoint, loader, uprobe, lsm, usdt. Unknown event types will be ignored. Type "base" is required by all other supported event types for correct reference counting. Set it to "" to disable ancestors completely. |
| tetragon.tetragon.processCacheGCInterval | string | `"30s"` | Configure the interval (suffixed with s for seconds, m for minutes, etc) for the process cache garbage collector. |
| tetragon.tetragon.processCacheSize | int | `65536` | Tetragon puts processes in an LRU cache. The cache is used to find ancestors for subsequently exec'ed processes. |
| tetragon.tetragon.prometheus.address | string | `""` | The address at which to expose metrics. Set it to "" to expose on all available interfaces. |
| tetragon.tetragon.prometheus.enabled | bool | `true` | Whether to enable exposing Tetragon metrics. |
| tetragon.tetragon.prometheus.metricsLabelFilter | string | `"namespace,workload,pod,binary"` | Comma-separated list of enabled metrics labels. The configurable labels are: namespace, workload, pod, binary. Unknown labels will be ignored. Removing some labels from the list might help reduce the metrics cardinality if needed. |
| tetragon.tetragon.prometheus.port | int | `2112` | The port at which to expose metrics. |
| tetragon.tetragon.prometheus.serviceMonitor.enabled | bool | `false` | Whether to create a 'ServiceMonitor' resource targeting the tetragon pods. |
| tetragon.tetragon.prometheus.serviceMonitor.extraLabels | object | `{}` | Extra labels to be added on the Tetragon ServiceMonitor. |
| tetragon.tetragon.prometheus.serviceMonitor.labelsOverride | object | `{}` | The set of labels to place on the 'ServiceMonitor' resource. |
| tetragon.tetragon.prometheus.serviceMonitor.scrapeInterval | string | `"60s"` | Interval at which metrics should be scraped. If not specified, Prometheus' global scrape interval is used. |
| tetragon.tetragon.redactionFilters | string | `""` | Filters to redact secrets from the args fields in Tetragon events. To perform redactions, redaction filters define RE2 regular expressions in the `redact` field. Any capture groups in these RE2 regular expressions are redacted and replaced with "*****".  For more control, you can select which binary or binaries should have their arguments redacted with the `binary_regex` field.  NOTE: This feature uses RE2 as its regular expression library. Make sure that you follow RE2 regular expression guidelines as you may observe unexpected results otherwise. More information on RE2 syntax can be found [here](https://github.com/google/re2/wiki/Syntax).  NOTE: When writing regular expressions in JSON, it is important to escape backslash characters. For instance `\Wpasswd\W?` would be written as `{"redact": "\\Wpasswd\\W?"}`.  As a concrete example, the following will redact all passwords passed to processes with the "--password" argument:    {"redact": ["--password(?:\\s+|=)(\\S*)"]}  Now, an event which contains the string "--password=foo" would have that string replaced with "--password=*****".  Suppose we also see some passwords passed via the -p shorthand for a specific binary, foo. We can also redact these as follows:    {"binary_regex": ["(?:^|/)foo$"], "redact": ["-p(?:\\s+|=)(\\S*)"]}  With both of the above redaction filters in place, we are now redacting all password arguments.  Optionally, you can specify a custom replacement string using the `redact_str` field. If not specified, it defaults to "*****". This is useful for distinguishing different redaction rules:    {"redact": ["--password(?:\\\\s+|=)(\\\\S*)"], "redact_str": "<redacted:password>"}  |
| tetragon.tetragon.resources | object | `{"limits":{"memory":"1Gi"},"requests":{"cpu":"100m","memory":"256Mi"}}` | Resources of the Tetragon agent container. The agent keeps its process cache (`processCacheSize`) and its BPF maps in memory, so memory scales with the number of processes on the node rather than with the request rate. Only memory is capped: a CPU limit would throttle the ring buffer reader and lose events. |
| tetragon.tetragon.securityContext.allowPrivilegeEscalation | bool | `false` |  |
| tetragon.tetragon.securityContext.appArmorProfile.type | string | `"Unconfined"` |  |
| tetragon.tetragon.securityContext.capabilities.add[0] | string | `"SYS_ADMIN"` |  |
| tetragon.tetragon.securityContext.capabilities.add[1] | string | `"SYS_PTRACE"` |  |
| tetragon.tetragon.securityContext.capabilities.add[2] | string | `"SYS_RESOURCE"` |  |
| tetragon.tetragon.securityContext.capabilities.add[3] | string | `"DAC_OVERRIDE"` |  |
| tetragon.tetragon.securityContext.capabilities.add[4] | string | `"SYSLOG"` |  |
| tetragon.tetragon.securityContext.capabilities.drop[0] | string | `"ALL"` |  |
| tetragon.tetragon.securityContext.privileged | bool | `false` |  |
| tetragon.tetragon.startupProbe | object | `{}` | Overrides the default startupProbe for the tetragon container. |
| tetragon.tetragon.usePerfRingBuffer | bool | `false` |  |
| tetragon.tetragonOperator.affinity.podAntiAffinity.preferredDuringSchedulingIgnoredDuringExecution[0].podAffinityTerm.labelSelector.matchLabels."app.kubernetes.io/name" | string | `"tetragon-operator"` |  |
| tetragon.tetragonOperator.affinity.podAntiAffinity.preferredDuringSchedulingIgnoredDuringExecution[0].podAffinityTerm.topologyKey | string | `"kubernetes.io/hostname"` |  |
| tetragon.tetragonOperator.affinity.podAntiAffinity.preferredDuringSchedulingIgnoredDuringExecution[0].weight | int | `100` |  |
| tetragon.tetragonOperator.annotations | object | `{}` | Annotations for the Tetragon Operator Deployment. |
| tetragon.tetragonOperator.containerSecurityContext | object | `{"allowPrivilegeEscalation":false,"capabilities":{"drop":["ALL"]},"runAsGroup":65532,"runAsNonRoot":true,"runAsUser":65532}` | securityContext for the Tetragon Operator Deployment Pod container. |
| tetragon.tetragonOperator.enabled | bool | `true` | Enables the Tetragon Operator. |
| tetragon.tetragonOperator.extraLabels | object | `{}` | Extra labels to be added on the Tetragon Operator Deployment. |
| tetragon.tetragonOperator.extraPodLabels | object | `{}` | Extra labels to be added on the Tetragon Operator Deployment Pods. |
| tetragon.tetragonOperator.extraVolumeMounts | list | `[]` |  |
| tetragon.tetragonOperator.extraVolumes | list | `[]` | Extra volumes for the Tetragon Operator Deployment. |
| tetragon.tetragonOperator.failoverLease | object | `{"enabled":false,"leaseDuration":"15s","leaseRenewDeadline":"5s","leaseRetryPeriod":"2s","namespace":""}` | Lease handling for an automated failover when running multiple replicas |
| tetragon.tetragonOperator.failoverLease.enabled | bool | `false` | Enable lease failover functionality |
| tetragon.tetragonOperator.failoverLease.leaseDuration | string | `"15s"` | If a lease is not renewed for X duration, the current leader is considered dead, a new leader is picked |
| tetragon.tetragonOperator.failoverLease.leaseRenewDeadline | string | `"5s"` | The interval at which the leader will renew the lease |
| tetragon.tetragonOperator.failoverLease.leaseRetryPeriod | string | `"2s"` | The timeout between retries if renewal fails |
| tetragon.tetragonOperator.failoverLease.namespace | string | `""` | Kubernetes Namespace in which the Lease resource is created. Defaults to the namespace where Tetragon is deployed in, if it's empty. |
| tetragon.tetragonOperator.forceUpdateCRDs | bool | `false` |  |
| tetragon.tetragonOperator.hostUsers | bool | `true` | Run the Tetragon Operator Deployment Pods in the host user namespace. The operator needs no host access, set to false to run it in a user namespace. Requires Kubernetes 1.33 or later. |
| tetragon.tetragonOperator.image | object | `{"override":null,"pullPolicy":"IfNotPresent","repository":"quay.io/cilium/tetragon-operator","tag":"v1.8.0"}` | tetragon-operator image. |
| tetragon.tetragonOperator.nameOverride | string | `""` | The name of the Tetragon Operator deployment. |
| tetragon.tetragonOperator.nodeSelector | object | `{}` | Steer the Tetragon Operator Deployment Pod placement via nodeSelector, tolerations and affinity rules. |
| tetragon.tetragonOperator.podAnnotations | object | `{}` | Annotations for the Tetragon Operator Deployment Pods. |
| tetragon.tetragonOperator.podInfo.enabled | bool | `false` | Enables the PodInfo CRD and the controller that reconciles PodInfo custom resources. |
| tetragon.tetragonOperator.podSecurityContext | object | `{}` | securityContext for the Tetragon Operator Deployment Pods. |
| tetragon.tetragonOperator.priorityClassName | string | `""` | priorityClassName for the Tetragon Operator Deployment Pods. |
| tetragon.tetragonOperator.prometheus.address | string | `""` | The address at which to expose Tetragon Operator metrics. Set it to "" to expose on all available interfaces. |
| tetragon.tetragonOperator.prometheus.enabled | bool | `true` | Enables the Tetragon Operator metrics. |
| tetragon.tetragonOperator.prometheus.port | int | `2113` | The port at which to expose metrics. |
| tetragon.tetragonOperator.prometheus.serviceMonitor.enabled | bool | `false` | Whether to create a 'ServiceMonitor' resource targeting the tetragonOperator pods. |
| tetragon.tetragonOperator.prometheus.serviceMonitor.extraLabels | object | `{}` | Extra labels to be added on the Tetragon Operator ServiceMonitor. |
| tetragon.tetragonOperator.prometheus.serviceMonitor.labelsOverride | object | `{}` | The set of labels to place on the 'ServiceMonitor' resource. |
| tetragon.tetragonOperator.prometheus.serviceMonitor.scrapeInterval | string | `"60s"` | Interval at which metrics should be scraped. If not specified, Prometheus' global scrape interval is used. |
| tetragon.tetragonOperator.replicas | int | `1` | Number of replicas to run for the tetragon-operator deployment |
| tetragon.tetragonOperator.resources | object | `{"limits":{"cpu":"500m","memory":"128Mi"},"requests":{"cpu":"10m","memory":"64Mi"}}` | resources for the Tetragon Operator Deployment Pod container. |
| tetragon.tetragonOperator.securityContext | object | `{}` | securityContext for the Tetragon Operator Deployment Pod container. (DEPRECATED: Use containerSecurityContext instead. TODO: Remove in v1.6.0) |
| tetragon.tetragonOperator.serviceAccount | object | `{"annotations":{},"create":true,"name":""}` | tetragon-operator service account. |
| tetragon.tetragonOperator.strategy | object | `{"rollingUpdate":{"maxSurge":1,"maxUnavailable":0},"type":"RollingUpdate"}` | resources for the Tetragon Operator Deployment update strategy |
| tetragon.tetragonOperator.tolerations | list | `[]` |  |
| tetragon.tetragonOperator.tracingPolicy.enabled | bool | `true` | Enables the TracingPolicy and TracingPolicyNamespaced CRD creation. |
| tetragon.tolerations[0].operator | string | `"Exists"` |  |
| tetragon.updateStrategy | object | `{}` |  |
| tracingPolicies.enabled | bool | `true` | Render the TracingPolicy resources of this chart. The CRDs they need are created by the Tetragon operator (`crds.installMethod`) |
| tracingPolicies.enforcement.enabled | bool | `false` | Install the bundled enforcement policies. These policies SIGKILL the process that matched (block-host-escape first denies the operation), which can take down a legitimate workload if its behaviour was not reviewed first — keep this off until it was |
| tracingPolicies.enforcement.namespaces | list | `[]` | Namespaces for chart-owned enforcement policies. An empty list installs none in the default mode. Must be empty in sessionPolicies mode, where enabled enforcement bundles instead apply to every session namespace. |
| tracingPolicies.enforcement.policies | list | `[]` | Bundled enforcement policies to install, by file name (without the extension) in `resources/tracing-policies/enforcement`. In sessionPolicies mode, block-sensitive-file-write and block-kernel-module-load are rejected |
| tracingPolicies.extra | list | `[]` | Policies defined inline instead of coming from the bundles. Each item: `name` (required), `spec` (required, a TracingPolicy spec), `namespace` (optional — when set the policy is rendered as a TracingPolicyNamespaced in that namespace instead of cluster-wide) |
| tracingPolicies.observation.enabled | bool | `true` | Install the bundled observation policies. They carry no enforcing action, they only make the matching kernel events show up in the Tetragon event stream |
| tracingPolicies.observation.policies | list | `["sensitive-file-access","process-credential-changes","host-escape-attempts","serviceaccount-token-access","kernel-module-load","dangerous-capabilities","process-injection","crypto-miner-execution"]` | Bundled observation policies to install, by file name (without the extension) in `resources/tracing-policies/observation`. Installed cluster-wide as TracingPolicy resources, or published in the session catalog |
| tracingPolicies.sessionPolicies.catalogName | string | `"klastro-session-tracing-policies"` |  |
| tracingPolicies.sessionPolicies.enabled | bool | `false` | Publish the selected bundles as a ConfigMap for klastro-controller. Replaces all chart-owned policies with per-session namespaced policies. Enforcement, when explicitly enabled below, applies to every session. Only block-host-escape and block-crypto-miner-execution are accepted there; the other blocking bundles fail rendering in this mode. |
| tracingPolicies.sessionPolicies.enforceByDefault | object | `{"enabled":false,"monitorOnly":[],"syscallOverride":false}` | Install every observation policy in enforcing form (SIGKILL, and EPERM first where the hook allows it), except the ones listed in monitorOnly. Combined with `observation.policies: ["*"]`, a policy added to the chart later blocks by default |
| tracingPolicies.sessionPolicies.enforceByDefault.monitorOnly | list | `[]` | Observation policies that stay report-only when enforceByDefault is on, because a legitimate session triggers them |
| tracingPolicies.sessionPolicies.enforceByDefault.syscallOverride | bool | `false` | Also fail syscall kprobes with EPERM before the SIGKILL. Needs the kernel's bpf_override_return helper (CONFIG_BPF_KPROBE_OVERRIDE); without it Tetragon refuses to load the policy. Talos kernels lack it |
| tracingPolicies.sessionPolicies.podSelector | object | `{}` | Install the selected bundles once, as cluster-wide TracingPolicies that select session pods with this label selector, instead of publishing the catalog. Something else must label every session pod (an admission policy): an unlabelled pod is not watched. Empty publishes the catalog |
| victoriaMetrics.enabled | bool | `false` | Render VMServiceScrape and VMRule resources instead of Prometheus Operator resources |
| victoriaMetrics.rules.enabled | bool | `true` | Render the bundled alert groups as VMRules |
| victoriaMetrics.rules.exclude | list | `[]` | Bundled rule files (resources/prometheus-rules, without the extension) to leave out, e.g. when the events are alerted on elsewhere |
| victoriaMetrics.serviceScrapes.enabled | bool | `true` | Scrape both the Tetragon agent and its operator |
| victoriaMetrics.serviceScrapes.interval | string | `"30s"` | Interval used for both metrics endpoints |

## Runtime security posture

The chart installs the Tetragon agent DaemonSet and the operator that owns the
TracingPolicy CRDs, and on top of them two bundles of policies that this
repository ships in `resources/tracing-policies`:

| Bundle | Rendered as | Default | Effect |
|--------|-------------|---------|--------|
| `observation` | `TracingPolicy` (cluster-wide) | installed | reports the matching kernel events, changes no workload behaviour |
| `enforcement` | `TracingPolicyNamespaced` (per namespace) | not installed | **SIGKILLs** the process that matched (`block-host-escape` first denies the operation with `EPERM`) |

Process execution and exit visibility needs no policy at all: the agent reports
`PROCESS_EXEC` and `PROCESS_EXIT` for every container as soon as it runs.

### Controller-managed session policies

For Klastro's dynamic learner and authoring namespaces, enable
`tracingPolicies.sessionPolicies.enabled`. The chart then publishes the selected
observation and enforcement specs in the `policies.json` key of the
`klastro-session-tracing-policies` ConfigMap in the release namespace, instead of
creating any tracing policies itself. Configure the matching catalog namespace
and name under the controller's `controllerConfig.sessionTracingPolicies`.

The controller creates `TracingPolicyNamespaced` resources before provisioning
session workloads, repairs drift, and prunes only its own obsolete policies.
Resources are owned by their namespace, so namespace deletion removes them.
Observation policies use `policy-mode: monitor`; blocking bundles are explicitly
opt-in and use `policy-mode: enforce`.

In this mode `enforcement.namespaces` and `extra` must be empty. Enabling an
enforcement bundle applies it to **every session**, whatever its lab backend, so
only the two policies that no session ever triggers legitimately are accepted:

```yaml
tracingPolicies:
  sessionPolicies:
    enabled: true
  enforcement:
    enabled: true
    policies:
      - block-host-escape
      - block-crypto-miner-execution
```

`block-host-escape` uses the `file_permission` BPF LSM hook to deny the write or
read with `EPERM` before killing the process, because a SIGKILL alone lands after
a procfs or cgroupfs write has taken effect. It needs the BPF LSM enabled on the
nodes (`bpf` in `/sys/kernel/security/lsm`, the Talos default); where it is not,
the policy fails to load and `TetragonTracingPolicyLoadFailed` fires.

Every other enforcement bundle fails rendering in this mode. In particular
`block-sensitive-file-write` and `block-kernel-module-load` cannot be used: the SSH executor and terminal pods of every session write `/root/.ssh`,
machine bootstrap installs packages into `/usr/bin`, and Sysbox labs load host
kernel modules. klastro-controller also rejects a catalog whose enforcement
policies have a selector without the `Pid NotIn host_ns` guard, so a Kata shim or
hypervisor process attributed to a lab pod can never be killed. Kata and KubeVirt
lab machines run in a guest kernel the node agent does not see; enforcement there
covers the session's container-level pods. An empty catalog array removes managed
policies; missing or malformed catalogs fail reconciliation. Disabling the
controller feature leaves existing policies in place.

The agents still run on every node and collect base process lifecycle events.
Klastro GitOps restricts JSON export to learner and authoring namespaces using
Tetragon 1.7.1's `namespace_regex` filter. Export filtering does not restrict
unfiltered gRPC clients, internal process tracking, or metrics.

Policy resource creation is not proof of agent loading. Without runtime hooks,
upstream describes namespace association as best effort; verify agent policy
states before enabling blocking. During migration, publish the catalog and
deploy the new controller before pruning old cluster-wide policies. See the
controller's `docs/tetragon-session-security.md` for the detailed rollout.

### Bundled policies

Every enforcement policy, and every observation policy except
`sensitive-file-access`, is scoped to containers (Pid namespace not the host).
Observation policies are report-only. The four enforcement policies are the
kill-on-match twins of observation policies with a narrow match set; only
`block-host-escape` and `block-crypto-miner-execution` are safe for every Klastro
session (see above). The others are detection-only on purpose (their trigger is
legitimate in some lab scenarios, so it is a signal to correlate, not a safe kill
point).

| Observation policy | Reports | Enforcement twin |
|--------------------|---------|------------------|
| `sensitive-file-access` | reads of credential/boot files, writes into executable dirs | `block-sensitive-file-write` |
| `process-credential-changes` | `commit_creds` — setuid/capability/userns privilege changes | — |
| `host-escape-attempts` | writes to `core_pattern`/`modprobe`/`sysrq`/cgroup `release_agent`, reads of `/proc/kcore` | `block-host-escape` |
| `serviceaccount-token-access` | reads of a mounted Kubernetes ServiceAccount token | — (fires for platform pods at start-up) |
| `kernel-module-load` | `init_module`/`finit_module` — a container loading a module into the host kernel (kernel autoloads are not matched) | `block-kernel-module-load` (Kata-backed namespaces only — sysbox labs share the host kernel and load modules legitimately) |
| `dangerous-capabilities` | use of `CAP_SYS_MODULE`/`RAWIO`/`BOOT`/`TIME` | — |
| `process-injection` | `ptrace` attach / cross-process memory writes | — (legitimate for debugging labs) |
| `crypto-miner-execution` | exec of a known miner binary by name | `block-crypto-miner-execution` |

The alert rules in `resources/prometheus-rules/tetragon-security-events.yaml` fire
off the per-policy `tetragon_policy_events_total` metric, so the near-zero-false-
positive policies (host escape, kernel module, cryptominer) page on a single
event even where no event-log pipeline ships the raw events.

Enforcement takes two explicit decisions, a policy and a namespace, and stays
off until both are made:

```yaml
tracingPolicies:
  enforcement:
    enabled: true
    policies:
      - block-sensitive-file-write
    namespaces:
      - a-namespace-whose-workloads-you-have-already-observed
```

Policies that are not in either bundle go to `tracingPolicies.extra`, which
renders a `TracingPolicy` (or a `TracingPolicyNamespaced`, when `namespace` is
set) from an inline spec.

### Notes on the node

* The agent runs privileged, on the host network and with the host `/proc`
  mounted. That is what the eBPF sensor needs; on a cluster with Pod Security
  admission the namespace it runs in must be labelled
  `pod-security.kubernetes.io/enforce: privileged`.
* `crds.installMethod` is left at the upstream default, `operator`: the Tetragon
  operator creates the CRDs. The policy resources of this chart carry an Argo CD
  sync wave so they are applied after the operator, not before it.
* Talos Linux 1.12+ needs the upstream chart's `tetragon.extraHostPathMounts`
  setting for `/sys/kernel/tracing` on the agent DaemonSet.

## Monitoring

The upstream chart's `ServiceMonitor` resources and this wrapper's
`PrometheusRule` resources require Prometheus Operator CRDs. On a cluster with
VictoriaMetrics only, leave `prometheus.enabled: false`, enable the wrapper's
`victoriaMetrics` resources, and turn off both upstream `serviceMonitor`
switches. Keep the upstream metrics endpoints enabled so their Services exist:

```yaml
prometheus:
  enabled: false
victoriaMetrics:
  enabled: true
tetragon:
  tetragon:
    prometheus:
      enabled: true
      serviceMonitor:
        enabled: false
  tetragonOperator:
    prometheus:
      enabled: true
      serviceMonitor:
        enabled: false
```

The wrapper then renders two `VMServiceScrape` resources and the bundled alerts
as `VMRule` resources. The dashboard ConfigMap is available in either mode.

## Installing the Chart

### With Helm

To install the chart with the release name `my-release`:

```bash
helm repo add ekp-helm https://edixos.github.io/ekp-helm
helm install ekp-helm/tetragon
```

### With ArgoCD

Add new application as:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: tetragon
spec:
  project: infra

  source:
    repoURL: "https://edixos.github.io/ekp-helm"
    targetRevision: "0.1.12"
    chart: tetragon
    path: ''
    helm:
      values: |

  destination:
    server: https://kubernetes.default.svc
    namespace: "cnrm-system"
  syncPolicy:
    automated:
      prune: true
```

## Develop

### Update documentation

Chart documentation is generated with [helm-docs](https://github.com/norwoodj/helm-docs) from `values.yaml` file.
After file modification, regenerate README.md with command:

```bash
docker run --rm -it -v $(pwd):/helm --workdir /helm jnorwood/helm-docs:v1.14.2 helm-docs
```

### Run linter

```bash
docker run --rm -it -w /charts -v $(pwd)/../../:/charts quay.io/helmpack/chart-testing:v3.12.0 ct lint --charts /charts/charts/tetragon --config /charts/charts/tetragon/ct.yaml
```

### Run pluto

In order to check if the api-version used in this chart are not deprecated, or worse, removed, we use pluto to check it:

```
docker run --rm -it -v $(pwd):/apps -v pluto:/pluto alpine/helm:3.17 template tetragon . -f tests/pluto/values.yaml --output-dir /pluto
docker run --rm -it -v pluto:/data us-docker.pkg.dev/fairwinds-ops/oss/pluto:v5 detect-files -d /data -o yaml --ignore-deprecations -t "k8s=v1.31.0,cert-manager=v1.17.0,istio=v1.24.0" -o wide
docker volume rm pluto
```
