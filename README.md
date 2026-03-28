# aws-eks-istio-platform-poc

A Python POC demonstrating AWS EKS platform engineering with Istio service mesh for a public sector DevOps Engineer role.

## What This POC Demonstrates

- **EKS Platform Engineering** — cluster lifecycle management, node group scaling (ON_DEMAND / SPOT / FARGATE), IRSA role registration, multi-cluster management
- **Istio Service Mesh** — VirtualService weighted routing, DestinationRule traffic policies, PeerAuthentication mTLS enforcement (STRICT / PERMISSIVE / DISABLED), mesh-wide vs namespace-scoped policies
- **Helm Chart Management** — release lifecycle (install, upgrade, uninstall), chart validation, semantic versioning enforcement, multi-namespace promotion
- **Secrets Management** — AWS Secrets Manager + Kubernetes CSI integration patterns, rotation lifecycle, rotation policy scheduling, namespace-scoped secrets
- **GitOps Reconciliation** — ArgoCD-style drift detection (ADDED / REMOVED), sync state management, out-of-sync reporting, reconciliation engine

## Project Structure

```
aws-eks-istio-platform-poc/
├── eks_platform/cluster_manager.py   # EKS cluster + node group + IRSA management
├── istio_mesh/mesh_config.py         # Istio VirtualService, DestinationRule, PeerAuthentication
├── helm_manager/helm_release.py      # Helm release lifecycle and chart validation
├── secrets_manager/secrets_store.py  # AWS Secrets Manager + CSI integration patterns
├── gitops/reconciler.py              # GitOps drift detection and reconciliation
└── tests/                            # ~100 pytest tests covering all modules
```

## Running Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
pytest tests/ -v --cov=. --cov-report=term-missing
```

## Technology Stack

Python 3.8+ | pytest | dataclasses | enum | No external dependencies
