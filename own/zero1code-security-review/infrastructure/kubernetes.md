<!--
aggiunta di zero1code: not part of getsentry/skills; written by zero1code for zero1code-security-review.
Reference material based on the OWASP Cheat Sheet Series (https://cheatsheetseries.owasp.org/), CC BY-SA 4.0;
this file is licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/).
-->

# Kubernetes Security Patterns

## Overview

Kubernetes security lives in manifests (Deployments, Pods, Services, Ingresses, RBAC objects, NetworkPolicies), Helm charts and Kustomize overlays, and the cluster components themselves. A permissive manifest turns one compromised container into node or cluster compromise.

Review YAML as it will be applied: Helm templates need their `values.yaml` and per-environment overrides read together, and Kustomize patches can fix or break a base. Report only what is exploitable given that rendered result. Do not run `kubectl`, `helm` or scanners unless the user asks; commands here are illustrations and the grep patterns at the end are the primary tool.

---

## Pod and Container securityContext

### Privileged containers

```yaml
# VULNERABLE: privileged = near-full access to the node
containers:
  - name: app
    image: registry.example.com/app:1.4.2
    securityContext:
      privileged: true

# VULNERABLE: privilege escalation allowed (the default when unset)
securityContext:
  allowPrivilegeEscalation: true

# VULNERABLE: dangerous capabilities
securityContext:
  capabilities:
    add: ["SYS_ADMIN", "NET_ADMIN", "SYS_PTRACE", "SYS_MODULE", "ALL"]

# SAFE: restricted-style container
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  runAsNonRoot: true
  runAsUser: 10001
  readOnlyRootFilesystem: true
  seccompProfile:
    type: RuntimeDefault
  capabilities:
    drop: ["ALL"]
    add: ["NET_BIND_SERVICE"]   # only if binding a port below 1024
```

Notes on severity:
- `privileged: true` and `SYS_ADMIN` on an application workload: High. Common legitimate cases are CNI plugins, CSI node drivers, node-level agents (log collectors, runtime security tools) living in `kube-system` or a dedicated infra namespace; treat those as context, not findings.
- `runAsNonRoot` missing, `readOnlyRootFilesystem` missing, `drop: ["ALL"]` missing: hardening gaps. Report only when a baseline/restricted policy is claimed by the repo (labels, docs, admission config) and the manifest violates it, or when combined with another exposure.
- `runAsUser: 0` explicit root is stronger than an unset value, since the image might already run as a non-root user. Check the Dockerfile `USER` (see `docker.md`).

### Host namespaces and ports

```yaml
# VULNERABLE: shares the node's network, process and IPC namespaces
spec:
  hostNetwork: true      # reaches node-local services, bypasses NetworkPolicy
  hostPID: true          # sees and can signal every node process
  hostIPC: true

# VULNERABLE: binds a node port directly
ports:
  - containerPort: 8080
    hostPort: 8080

# SAFE: all unset / false
```

`hostNetwork: true` is routine for ingress controllers and some CNI/DNS agents. Flag it on application workloads that have no stated reason.

### hostPath and sensitive mounts

```yaml
# VULNERABLE: container runtime socket = root on the node
volumes:
  - name: docker
    hostPath:
      path: /var/run/docker.sock
# Also: /run/containerd/containerd.sock, /var/run/crio/crio.sock

# VULNERABLE: entire node filesystem or sensitive directories
hostPath: { path: / }
hostPath: { path: /etc }
hostPath: { path: /var/lib/kubelet }
hostPath: { path: /root }
hostPath: { path: /proc }

# VULNERABLE: writable hostPath mounted over a path the container can use to plant files
volumeMounts:
  - name: logs
    mountPath: /host-logs      # no readOnly: true

# SAFE: emptyDir, PVC, configMap/secret/projected volumes
volumes:
  - name: cache
    emptyDir: {}
```

A mounted container runtime socket is a Critical finding for workloads that are not the node-level tool built for it. CI runners that build images by mounting the Docker socket are a recurring real-world case: report it (suggest rootless build tools such as Kaniko or BuildKit) unless the cluster is a throwaway single-tenant runner pool.

---

## Pod Security Standards (Admission)

Pod Security Admission applies levels `privileged`, `baseline` and `restricted` per namespace through labels:

```yaml
# SAFE: namespace enforces the restricted profile
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted

# VULNERABLE (weak): application namespace explicitly opted out
metadata:
  labels:
    pod-security.kubernetes.io/enforce: privileged
```

What to check:
- Namespaces for application workloads with `enforce: privileged`, or with no `pod-security.kubernetes.io/*` labels and no alternative policy engine (Kyverno, OPA Gatekeeper, ValidatingAdmissionPolicy) in the repo. Missing labels are only a finding when the repo claims a policy it does not apply; otherwise note it.
- `kube-system` and infra namespaces are expected to be `privileged`.
- Exemptions in the `AdmissionConfiguration` for broad namespaces or users.
- PodSecurityPolicy (`policy/v1beta1`) was removed in Kubernetes 1.25; manifests still using it describe a policy that no longer exists on a supported cluster.

---

## RBAC

### Cluster-admin and wide bindings

```yaml
# VULNERABLE: cluster-admin granted to a workload service account
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: app-admin
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-admin
subjects:
  - kind: ServiceAccount
    name: app
    namespace: default

# VULNERABLE: bound to all authenticated users or an anonymous group
subjects:
  - kind: Group
    name: system:authenticated     # also: system:unauthenticated, system:anonymous
    apiGroup: rbac.authorization.k8s.io

# SAFE: namespaced Role + RoleBinding with the minimum verbs
kind: Role
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["app-config"]
    verbs: ["get"]
```

### Wildcards and dangerous verbs

```yaml
# VULNERABLE: everything on everything
rules:
  - apiGroups: ["*"]
    resources: ["*"]
    verbs: ["*"]

# VULNERABLE: reading all secrets cluster-wide (or in a namespace holding other apps' secrets)
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
# list/watch on secrets returns every secret's content, not just names

# VULNERABLE: privilege-escalation verbs
verbs: ["escalate", "bind", "impersonate"]
resources: ["clusterroles", "roles", "clusterrolebindings", "rolebindings", "users", "groups", "serviceaccounts"]

# Other escalation paths for a workload identity:
#   create pods / pods/exec / pods/attach    (run code as any service account in the namespace)
#   create serviceaccounts/token              (mint tokens)
#   patch/update deployments, daemonsets      (change what runs under a stronger account)
#   create/update validating|mutating webhook configurations
#   nodes/proxy                               (reaches the kubelet API)
```

Judge by the subject: a controller or operator that manages other workloads legitimately needs broad rights, but a web application's ServiceAccount does not. Trace the `subjects` of each binding to the workload that uses that ServiceAccount before deciding.

Default ServiceAccounts: binding roles to `default` grants the rights to every pod in the namespace that does not name another account. Flag binding anything beyond trivial rights to `default`.

### ServiceAccount tokens

```yaml
# VULNERABLE: token mounted in a pod that never calls the Kubernetes API
spec:
  serviceAccountName: app        # token is auto-mounted by default

# SAFE: disabled where the API is not used
spec:
  automountServiceAccountToken: false
```

The finding becomes concrete when the same pod's service account has meaningful rights (see above) or the pod is internet-facing: an RCE in the app then yields a Kubernetes API credential. A token with no bound rights is low risk.

---

## Secrets and Configuration

```yaml
# VULNERABLE: secret value in a manifest committed to the repo (base64 is not encryption)
apiVersion: v1
kind: Secret
metadata:
  name: db
type: Opaque
data:
  password: U3VtbWVyMjAyNCE=
stringData:
  api_key: sk-live-abc123

# VULNERABLE: secret in a ConfigMap
kind: ConfigMap
data:
  DATABASE_URL: postgres://admin:Summer2024!@db:5432/app

# VULNERABLE: literal secret in container env
env:
  - name: DB_PASSWORD
    value: "Summer2024!"

# SAFER: reference to a Secret object (value kept out of the manifest)
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: db
        key: password

# SAFE: External Secrets / Sealed Secrets / SOPS-encrypted file / CSI secrets store
kind: ExternalSecret
```

Details:
- Mounting secrets as files is usually preferred over environment variables (variables leak through crash dumps, `/proc`, child processes and some debug endpoints), but treat that as a hardening comment.
- Kubernetes Secrets are only base64-encoded in etcd unless encryption at rest is configured (`EncryptionConfiguration`); this is a cluster-level setting that manifests rarely show. Mention only if the repo manages the control plane.
- Placeholder values (`changeme`, `REPLACE_ME`, `{{ .Values.x }}`, empty strings) and `kind: Secret` examples in docs are not findings.
- `imagePullSecrets` content (`.dockerconfigjson`) committed in plain form is a real credential: flag it.

### Helm charts

```yaml
# values.yaml -- VULNERABLE: real credentials as chart defaults
postgresql:
  auth:
    password: "Summer2024!"
ingress:
  annotations: {}
adminToken: "ghp_xxxxxxxxxxxxxxxxxxxx"

# SAFE: reference an existing secret
postgresql:
  auth:
    existingSecret: db-credentials
```

Check `values*.yaml`, `templates/secret.yaml` (does it `b64enc` a plaintext value from `values`?), and `helm install --set` lines in CI scripts with literal passwords. Default values that are obvious dev placeholders and documented as "override in production" are not findings; a default admin password that ships to production unchanged is.

---

## Network Exposure

### NetworkPolicy

```yaml
# Absence is the issue: with no NetworkPolicy, every pod can reach every other pod
# (and often the node network and cloud metadata endpoint).

# SAFE: default deny in the namespace, then explicit allows
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]

# VULNERABLE (weak): allow-all rule that cancels the policy
ingress:
  - {}
# or
ingress:
  - from:
      - ipBlock:
          cidr: 0.0.0.0/0
```

Report a missing NetworkPolicy only when you can show the consequence: a database or admin service in the same namespace as an internet-facing workload, with nothing else restricting it. A bare "no NetworkPolicy found" in a repo that holds one component of a larger deployment is Needs Verification at most, since policies may live elsewhere or the CNI may not enforce them. Also flag egress rules that leave the cloud metadata address (`169.254.169.254`) reachable from pods that do not need it when the workload is exposed to untrusted input.

### Services

```yaml
# VULNERABLE: admin/data service exposed outside the cluster
apiVersion: v1
kind: Service
metadata:
  name: postgres
spec:
  type: LoadBalancer        # internet-facing on most cloud providers
  ports:
    - port: 5432

# VULNERABLE: NodePort on a sensitive service (reachable on every node IP)
spec:
  type: NodePort
  ports:
    - port: 8443
      nodePort: 30443

# VULNERABLE: LoadBalancer open to everyone with no source restriction
spec:
  type: LoadBalancer
  # loadBalancerSourceRanges missing or ["0.0.0.0/0"]

# SAFE: internal only, or internal load balancer annotation / source ranges
spec:
  type: ClusterIP
```

Flag Services of type `LoadBalancer` / `NodePort` / `externalIPs` in front of databases, message brokers, dashboards, metrics (Prometheus, Grafana without auth), the Kubernetes Dashboard, Argo CD, Jenkins, etcd, or any `/debug` and `/admin` surface. A public web frontend exposed this way is expected.

### Ingress

```yaml
# VULNERABLE: sensitive host served without TLS
apiVersion: networking.k8s.io/v1
kind: Ingress
spec:
  rules:
    - host: admin.example.com
      http: { paths: [...] }
  # no spec.tls section, no redirect to HTTPS

# VULNERABLE: TLS verification and redirect disabled
metadata:
  annotations:
    nginx.ingress.kubernetes.io/ssl-redirect: "false"
    nginx.ingress.kubernetes.io/backend-protocol: "HTTPS"
    nginx.ingress.kubernetes.io/proxy-ssl-verify: "off"

# VULNERABLE: configuration snippet annotations accepting tenant input
# (nginx.ingress.kubernetes.io/configuration-snippet, server-snippet)
# letting a namespace owner inject config and read the controller's secrets

# SAFE
spec:
  tls:
    - hosts: ["admin.example.com"]
      secretName: admin-tls
```

An admin panel or API that handles credentials over plain HTTP is a finding. TLS may also be terminated by a cloud load balancer in front of the ingress; look at annotations and Terraform in the repo before flagging.

---

## Kubernetes Components and Dashboards

```yaml
# VULNERABLE: Kubernetes Dashboard with skip-login, or bound to cluster-admin
args:
  - --enable-skip-login
  - --disable-settings-authorizer
# plus a ClusterRoleBinding of cluster-admin to the dashboard's ServiceAccount

# VULNERABLE: kubelet configuration (kubeadm / KubeletConfiguration)
authentication:
  anonymous:
    enabled: true
authorization:
  mode: AlwaysAllow
readOnlyPort: 10255           # unauthenticated read port; must be 0

# VULNERABLE: API server flags
--anonymous-auth=true         # only a finding if combined with permissive RBAC for system:anonymous
--insecure-port=8080          # removed in modern versions; indicates very old config
--authorization-mode=AlwaysAllow
--enable-admission-plugins=...   # without NodeRestriction
--profiling=true              # low

# VULNERABLE: etcd reachable without client certificates
--client-cert-auth=false
--listen-client-urls=http://0.0.0.0:2379
```

Also check: kube-proxy and metrics endpoints bound to `0.0.0.0` with no auth; Prometheus, Grafana or Argo CD UIs exposed with default credentials; managed-cluster Terraform (see `terraform.md`) with a public API endpoint open to `0.0.0.0/0` and no private access control.

---

## Images and Resources

### Image references

```yaml
# VULNERABLE: mutable tag, unpredictable content
image: app:latest
image: registry.example.com/app            # no tag means latest
imagePullPolicy: Always                    # alone this is fine; it matters with :latest

# VULNERABLE (weak): tag only, can be re-pushed
image: registry.example.com/app:1.4

# SAFE: digest pinned (tag optional for readability)
image: registry.example.com/app:1.4.2@sha256:3f1d2c...

# VULNERABLE: untrusted or public registry for a production workload
image: randomuser/tools:latest
```

Pinning by digest is the supply-chain-safe form; a specific version tag is acceptable in many teams. Report `:latest`/missing tags as Medium at most and only on production-bound manifests (not on `examples/`, `dev` overlays, or CI test jobs). Check for admission policies that verify image signatures (Kyverno `verifyImages`, Sigstore policy-controller): they change the answer.

### Resource limits

```yaml
# VULNERABLE (DoS): no limits, one pod can starve the node
containers:
  - name: app
    image: ...
    # resources: missing

# SAFE
resources:
  requests: { cpu: "100m", memory: "128Mi" }
  limits:   { cpu: "500m", memory: "256Mi" }
```

Missing limits is a reliability and noisy-neighbour problem; flag it as a security finding only for multi-tenant clusters or internet-facing workloads where resource exhaustion by an attacker is plausible. Namespace-level `LimitRange` and `ResourceQuota` objects may already provide defaults.

### Other pod-level settings

```yaml
# VULNERABLE: shared process namespace between containers in a pod
shareProcessNamespace: true               # low; matters with sidecars of different trust

# VULNERABLE: unsafe sysctls or procMount
securityContext:
  sysctls:
    - name: kernel.core_pattern
      value: "|/tmp/x"
  procMount: Unmasked

# VULNERABLE: AppArmor/seccomp explicitly disabled
seccompProfile:
  type: Unconfined
```

---

## Do Not Flag

- **System components and node agents** (CNI, CSI, kube-proxy, log shippers, runtime security agents, ingress controllers) in `kube-system` or an infra namespace using `privileged`, `hostNetwork`, `hostPath`, or broad RBAC, when that matches their upstream manifests.
- **Operators and controllers** with wide RBAC that matches what they manage; check the rules are not `*/*/*` when a narrower set is documented.
- **Dev, local and CI-test manifests** (`kind`, `minikube`, `docker-desktop`, `skaffold` dev profiles, directories named `dev`, `local`, `examples`, `testdata`) when clearly separated from production overlays.
- **Placeholders and templating**: `{{ .Values.x }}`, `${VAR}`, `changeme`, `REPLACE_ME`, `valueFrom.secretKeyRef`, `ExternalSecret`, `SealedSecret` and SOPS-encrypted blobs (`ENC[AES256_GCM,...]`).
- **Public frontends**: `LoadBalancer`/`Ingress` on 80/443 for services meant to be public.
- **Missing optional hardening** on workloads that already enforce the restricted profile through policy: do not duplicate what admission already guarantees.
- **Missing resource limits, `readOnlyRootFilesystem`, `:tag` versus digest** as standalone findings on internal tools; at most note them.
- **Missing NetworkPolicy** in a repo that does not manage the namespace's network layer.

## Flag These (Critical / High)

- Container runtime socket (`docker.sock`, containerd) or `/` mounted through `hostPath` into an application pod.
- `privileged: true`, `SYS_ADMIN`, `hostPID: true` on application workloads.
- `cluster-admin` (or `*/*/*`) bound to an application ServiceAccount, `default` ServiceAccount, `system:authenticated` or `system:anonymous`; `escalate`/`bind`/`impersonate` granted to workload identities; `secrets` `list`/`get` across the cluster for an app account.
- Real credentials in committed `Secret`, `ConfigMap`, `env.value`, `values.yaml` or `imagePullSecrets`.
- Database, broker, dashboard or admin UI exposed as `LoadBalancer`/`NodePort`/public Ingress without authentication or TLS.
- Kubernetes Dashboard with skip-login, kubelet with anonymous auth and `AlwaysAllow`, etcd reachable without client certificates.
- Ingress configuration snippets or `ssl-redirect: "false"` on a credential-handling host.

---

## Grep Patterns

```bash
# Privileged and escalation
grep -rnE "privileged:\s*true|allowPrivilegeEscalation:\s*true|runAsUser:\s*0\b|runAsNonRoot:\s*false" --include=*.yaml --include=*.yml --include=*.tpl .
grep -rnE "SYS_ADMIN|NET_ADMIN|SYS_PTRACE|SYS_MODULE|add:.*ALL" --include=*.yaml --include=*.yml .
grep -rnE "type:\s*Unconfined|procMount:\s*Unmasked" --include=*.yaml --include=*.yml .

# Host namespaces and mounts
grep -rnE "hostNetwork:\s*true|hostPID:\s*true|hostIPC:\s*true|hostPort:" --include=*.yaml --include=*.yml .
grep -rnE -A1 "hostPath:" --include=*.yaml --include=*.yml . | grep -E "path:\s*(/|/etc|/var/run|/var/lib/kubelet|/root|/proc)"
grep -rnE "docker\.sock|containerd\.sock|crio\.sock" --include=*.yaml --include=*.yml .

# Missing hardening (files without the setting)
grep -rLE "runAsNonRoot|readOnlyRootFilesystem" --include=*.yaml --include=*.yml .
grep -rLE "automountServiceAccountToken" --include=*.yaml --include=*.yml .
grep -rLE "limits:" --include=*.yaml --include=*.yml .

# Pod Security labels
grep -rn "pod-security.kubernetes.io" --include=*.yaml --include=*.yml .
grep -rnE "pod-security\.kubernetes\.io/enforce:\s*privileged" --include=*.yaml --include=*.yml .

# RBAC
grep -rnE "cluster-admin|system:anonymous|system:unauthenticated|system:authenticated" --include=*.yaml --include=*.yml .
grep -rnE "(verbs|resources|apiGroups):\s*\[?\s*\"?\*\"?" --include=*.yaml --include=*.yml .
grep -rnE "escalate|impersonate|\bbind\b" --include=*.yaml --include=*.yml .
grep -rnE -B2 -A3 "resources:.*secrets" --include=*.yaml --include=*.yml . | grep -E "get|list|watch"

# Secrets and configuration
grep -rnE "kind:\s*Secret" --include=*.yaml --include=*.yml .
grep -rnE "(password|secret|token|api[_-]?key)\"?:\s*[\"']?[A-Za-z0-9+/=_-]{8,}" --include=*.yaml --include=*.yml . | grep -vE "secretKeyRef|existingSecret|\{\{|\\$\{"
grep -rnE -A1 "name:\s*[A-Z_]*(PASSWORD|SECRET|TOKEN|KEY)[A-Z_]*" --include=*.yaml --include=*.yml . | grep "value:"
git ls-files | grep -E "(^|/)values.*\.ya?ml$"

# Network exposure
grep -rnE "type:\s*(LoadBalancer|NodePort)|externalIPs:|loadBalancerSourceRanges" --include=*.yaml --include=*.yml .
grep -rln "kind: NetworkPolicy" --include=*.yaml --include=*.yml . || echo "No NetworkPolicy objects"
grep -rnE "kind:\s*Ingress" -A25 --include=*.yaml --include=*.yml . | grep -E "tls:|ssl-redirect|configuration-snippet|server-snippet|proxy-ssl-verify"

# Images
grep -rnE "image:\s*\S+:latest|image:\s*[^:@ ]+\s*$" --include=*.yaml --include=*.yml .
grep -rn "image:" --include=*.yaml --include=*.yml . | grep -v "@sha256"

# Components
grep -rnE "enable-skip-login|anonymous-auth=true|insecure-port|AlwaysAllow|readOnlyPort:\s*[1-9]|client-cert-auth=false" .
```

---

## Testing Checklist

- [ ] No privileged containers, dangerous capabilities or host namespaces in application workloads
- [ ] No container runtime socket or sensitive `hostPath` mounted
- [ ] `allowPrivilegeEscalation: false`, non-root user, `drop: ["ALL"]`, seccomp `RuntimeDefault`
- [ ] Application namespaces enforce Pod Security `baseline` or `restricted` (or an equivalent policy engine)
- [ ] No `cluster-admin`, wildcard rules, `escalate`/`bind`/`impersonate`, or broad secret access for workload identities
- [ ] `automountServiceAccountToken: false` where the API is not used
- [ ] No plaintext secrets in manifests, ConfigMaps, `env`, `values.yaml`
- [ ] NetworkPolicy default deny with explicit allows for sensitive namespaces
- [ ] Databases and admin surfaces are `ClusterIP` or restricted; Ingress uses TLS
- [ ] Images pinned (digest where possible), from trusted registries
- [ ] Resource requests and limits set (or enforced by `LimitRange`)
- [ ] Dashboard, kubelet and etcd are not exposed or anonymous

---

## References

- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html)
- [OWASP Infrastructure as Code Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html)
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)
- [Kubernetes: Good practices for Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/)
- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
