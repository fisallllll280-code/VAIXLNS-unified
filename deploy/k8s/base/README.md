# Kubernetes deployment base

This is a single-replica, persistent SQLite deployment baseline. It deliberately uses Recreate strategy and one ReadWriteOnce volume. Do not scale replicas horizontally with SQLite; move to a shared transactional database and distributed queue before multi-replica operation.

## Prerequisites
- A Kubernetes cluster and kubectl.
- An image built and published from this repository to a registry accessible by the cluster. Replace `REPLACE_WITH_RELEASE_TAG` in `deployment.yaml` with an existing release tag published by the OCI workflow.
- A StorageClass that can provision a 10Gi ReadWriteOnce PVC.
- A Kubernetes Secret named `vaixlns-runtime-secrets` containing key `api-token`.

Create the secret out-of-band using your secret manager or secure terminal input. Never commit a populated Secret manifest.

## Apply
```sh
kubectl create namespace vaixlns --dry-run=client -o yaml | kubectl apply -f -
kubectl -n vaixlns create secret generic vaixlns-runtime-secrets --from-literal=api-token="$VAIXLNS_API_TOKEN"
kubectl apply -k deploy/k8s/base
kubectl -n vaixlns port-forward service/vaixlns 8000:8000
```

Open `http://127.0.0.1:8000/dashboard`.

Before production: pin image by digest, configure TLS ingress and network policy, backups/restore tests, external secret manager, resource tuning, monitoring, and security review. SQLite means one active replica only.
