# Energy-Aware Scheduling in Kubernetes for Edge Environments — Validation

Validation scripts and how-tos for the paper **"A Case Study on Energy-Aware Scheduling in Kubernetes for Edge Environments"** (Dalal Ali, Prof. Dr. Rute Sofia — fortiss GmbH, IIoT, Munich).

The experiments compare three pod-placement strategies on a Raspberry Pi–based K3s cluster: default Kubernetes scheduling, energy-based placement, and cost-based placement driven by the **PDLC-CA** greenness profile. The technical report is available at [`documentation/PDLC_CA_Technical_Report.pdf`](documentation/PDLC_CA_Technical_Report.pdf).

> **Note on code evolution:** PDLC-CA has since evolved into PDLC-CA-FC (2026), which adds federated cluster support. The paper and experiments target the earlier **PDLC-CA Standalone** release and were not updated.

---

## Background

This repository is a contribution to the [CODECO](https://codeco-project.eu/) Horizon Europe project, which extends Kubernetes (K8s) for orchestrating applications across Cloud-Edge-IoT (CEI) infrastructures.

Within CODECO, the **PDLC** (Privacy-preserving Decentralised Learning) component contains a sub-component called **PDLC-CA** (Context Awareness). PDLC-CA aggregates cross-layer metrics (compute, network, data) to produce per-node costs aligned with a user-selected *target performance profile* (e.g., Greenness or Resilience). These costs inform scheduling decisions without replacing the K8s scheduler.

The experiments here specifically validate the **Greenness profile** — `greenness_cost(n) = node_energy(n)` — by measuring cluster-wide energy consumption when pods are placed by each of the three methods.

---

## Requirements

### External dependency: PDLC-CA Standalone

Install **PDLC-CA Standalone** from the CODECO Eclipse GitLab before running the experiments:

```
https://gitlab.eclipse.org/eclipse-research-labs/codeco-project/privacy-preserving-decentralised-learning-and-context-awareness-pdlc/pdlc-ca
```

Use the `pdlc-ca-standalone` branch. The controller watches Custom Resource Definitions (CRDs) and computes per-node greenness and resilience costs, which `Validation.py` reads via `read_node_costs()`.

### Cluster

- A running **K3s** (or standard K8s) cluster with:
  - One master node accessible via `kubectl`
  - Three worker nodes labeled `env=pdlc` and tainted `allowed=true:NoSchedule`
- **Kube-Prometheus** deployed for metrics scraping (`kube-prometheus/`)
- **Kepler** deployed as a DaemonSet for per-node energy monitoring (`kepler/`)
- **Synthetic data generator** deployed to query Prometheus energy metrics and write them into ACM CRDs (required by PDLC-CA)

### Software (master node)

- Python ≥ 3.9
- Apache JMeter 5.6.3 (included in `Validation/Test_Workload/apache-jmeter-5.6.3/`)
- Python dependencies: `pip install -r requirements.txt`

---

## Hardware Setup

The paper experiments used the following cluster (fortiss IIoT Lab):

| Role        | Device         | Specs            | Hostname  |
|-------------|----------------|------------------|-----------|
| Master node | Laptop         | —                | master    |
| Worker node | Raspberry Pi 4 | 32 GB, 4 cores   | working3  |
| Worker node | Raspberry Pi 4 | 32 GB, 4 cores   | working4  |
| Worker node | Raspberry Pi 4 | 32 GB, 4 cores   | working5  |

Nodes are interconnected via Wireless LAN.

### Kepler on ARM (Raspberry Pi)

Kepler requires the kernel `CONFIG_DEBUG_INFO_BTF=y` flag. On ARM this means building a custom kernel. The experiments used Linux **6.6.22** with the custom label `codeco-v8+`. See the [Kepler documentation](https://sustainable-computing.io/usage/kepler/) for build instructions.

---

## Cluster Preparation

**1. Drain existing workloads** (exclude DaemonSets):

```bash
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data
```

**2. Label and taint the three worker nodes** so the scheduler uses only them:

```bash
kubectl label node <node-name> env=pdlc
kubectl taint node <node-name> allowed=true:NoSchedule
```

**3. Deploy monitoring and PDLC-CA:**

```bash
# Deploy Kube-Prometheus (adapt manifests in kube-prometheus/ as needed)
kubectl apply -f kube-prometheus/

# Deploy Kepler (adapt manifests in kepler/ as needed)
kubectl apply -f kepler/

# Deploy PDLC-CA Standalone controller
cd Validation/CA
bash apply-controller.sh
```

To remove the PDLC-CA controller:

```bash
bash Validation/CA/delete-controller.sh
```

**4. Deploy staging workloads** for the chosen pre-loaded configuration (see Experimental Configurations below):

```bash
kubectl apply -f Validation/Test_Workload/pre-loaded.yaml
```

---

## Experimental Design

The experiment compares how each scheduling method affects total cluster energy consumption when a new medium-sized test pod (`400m` CPU, `45 Mi` memory) is placed on one of the three worker nodes.

### Scheduling modes

| Mode       | Description                                                    |
|------------|----------------------------------------------------------------|
| `k8s`      | Default Kubernetes scheduler (node affinity to `env=pdlc`)    |
| `energy`   | Place on the node with the lowest current energy reading       |
| `cost`     | Place on the node with the lowest PDLC-CA greenness cost       |

### Workload sizes

| Abbreviation | CPU request | Load          |
|--------------|-------------|---------------|
| S WL (Small) | 300 m       | 5 or 15 RPS   |
| M (Medium)   | 400 m       | 10 or 20 RPS  |
| L (Large)    | 500 m       | 15 or 25 RPS  |

### Pre-loaded configurations

| Config | Node assignment (Pod size, Load)                                  | Description                     |
|--------|-------------------------------------------------------------------|---------------------------------|
| 1      | All nodes — no pre-loaded pods                                    | Baseline                        |
| 2      | All nodes — M (10 or 20 RPS)                                      | Uniform load                    |
| 3.1    | working3: L · working4: M · working5: S                           | Varied sizes and loads          |
| 3.2    | working3: S · working4: L · working5: M                           | Varied sizes and loads          |
| 3.3    | working3: M · working4: S · working5: L                           | Varied sizes and loads          |

Each configuration is run 5 times per scheduling mode. Metrics are collected before and after deploying the test pod, with an 8-minute JMeter load warm-up period between measurements.

---

## Running the Validation

```bash
cd Validation/Test_Workload
python Validation.py mode=<energy|cost|k8s>
```

**What the script does:**

1. Removes any leftover test pods from previous runs.
2. Deploys pre-loaded staging pods (`pre-loaded.yaml`) and starts background JMeter load.
3. Loops 5 times:
   - Waits 8 minutes for load to stabilise.
   - Records baseline energy, CPU, and PDLC-CA cost per node.
   - Deploys the test pod on the node selected by the active scheduling mode.
   - Runs JMeter test load for 8 minutes.
   - Records post-deployment metrics.
   - Appends results to a CSV file.
   - Cleans up the test pod.

**Updating output paths:** The CSV output paths inside `Validation.py` are hardcoded to `/home/codeco/PDLC/...`. Update these to match your environment before running.

---

## Repository Structure

```
.
├── documentation/
│   └── PDLC_CA_Technical_Report.pdf   # Full technical report (fortiss, Jan 2025)
├── kepler/                             # Kepler DaemonSet manifests
├── kube-prometheus/                    # Kube-Prometheus stack manifests
├── requirements.txt                    # Python dependencies (master node)
└── Validation/
    ├── CA/                             # PDLC-CA Standalone controller
    │   ├── CA_Component.py             # Computes greenness/resilience node costs
    │   ├── CA_Extractor.py             # Fetches normalised metrics from CRD volume
    │   ├── ca_controller/              # K8s YAML for the CA controller (CRD, RBAC, Deployment)
    │   ├── apply-controller.sh         # Deploy the CA controller
    │   ├── delete-controller.sh        # Remove the CA controller
    │   ├── Dockerfile                  # Container image for CA_Component
    │   ├── dns.yaml                    # DNS configuration
    │   └── requirements.txt
    ├── crd-extraction/
    │   └── ca_crd_extractor.py         # Reads PDLC-CA output CRDs into CSV
    ├── Staging Workloads/              # Pre-loaded workload application
    │   ├── app.py                      # Flask matrix-multiply service
    │   ├── Dockerfile
    │   ├── large.yaml / test.yaml      # Deployment manifests (large and medium sizes)
    │   ├── load_hpa.yaml               # HPA configuration
    │   └── requirements.txt
    └── Test_Workload/                  # Validation harness
        ├── Validation.py               # Main experiment script
        ├── utility.py                  # Helpers (get_metrics, read_node_costs, …)
        ├── pre-loaded.yaml             # Staging pod deployment manifest
        ├── test_service.yaml           # Service for the test pod
        ├── Demo.ipynb                  # Results analysis notebook
        ├── ca(energy).csv              # Sample results
        └── apache-jmeter-5.6.3/        # JMeter load generator
```

---

## Data Collection

Metrics recorded per run:

| Metric          | Source                              |
|-----------------|-------------------------------------|
| Node energy     | Kepler → Prometheus                 |
| CPU usage       | Kepler/Prometheus                   |
| Greenness cost  | PDLC-CA CRD (`read_node_costs()`)   |

Results are written to CSV with columns: `Run`, `Stage`, `Nodes_Energy`, `Node_Costs`, `Node_CPU`, `Total_Energy`, `Total_Cost`, `Fit_Node`.

Analysis is performed in `Validation/Test_Workload/Demo.ipynb`, comparing total cluster energy between the baseline (Stage 1) and post-deployment measurements (Stage 3) across scheduling methods and configurations.

---

## Authors

Dalal Ali (`ali@fortiss.org`), Prof. Dr. Rute Sofia (`sofia@fortiss.org`) — fortiss GmbH, IIoT, Munich, Germany.

## License

Apache-2.0 — see [`LICENSE`](LICENSE).
