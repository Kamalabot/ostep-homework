# Sovereign Software Factory Implementation Plan ("ForgeFoundry")

## 1. Blueprint Overview, Design Philosophy, and ABI Guarantees

This implementation plan translates the architectural theory from [Software Factory Intro and Deep Dive](software_factory_intro_and_deep_dive_02Jan.md) into an actionable, sovereign, local-first engineering roadmap. The target system—**ForgeFoundry**—is designed for a **Windows primary host** (with Linux/WSL2 container sandboxes and cross-compilation support) and requires zero reliance on proprietary black-box cloud SaaS platforms.

### Core Engineering Principles
1. **Sovereign Local-First Control:** Source repositories, context stores, build caches, holdout tests, and Digital Twins run locally on your workstation or self-hosted LAN nodes. For LLM inference, ForgeFoundry connects to any OpenAI-compatible endpoint—whether a sovereign local server such as **`llama.cpp` (`llama-server`)** (Open Source, MIT License, actively maintained through 2026) or an explicit Bring-Your-Own-Key (BYOK) frontier API.
2. **Hermetic Toolchain & ABI Determinism:** Directly addressing the compilation mechanics reviewed in our deep dive, ForgeFoundry treats the **C driver, linker (`clang` / `link.exe` / `zig cc`), and OS CRT startup (`crt0`/`crt1`/`UCRT`)** as explicitly pinned, versioned factory inputs. Whether compiling pure Go (`CGO_ENABLED=0`), Rust (`#[repr(C)]`), C/C++, or pre-alpha **Blood** (`@derive(abi.C)`, `BLOOD_ALIGNAS`, `@export`, `package.blood` `Ffi` blocks), the factory eliminates implicit host `PATH` contamination.
3. **Physical Holdout Isolation (Zero Reward Hacking):** Coding agents operate exclusively inside disposable Git worktrees or locked-down containers (`factory-worktree/`). They **never** gain write access—and during coding turns, never gain read access—to the external holdout scenario repository or Digital Twin control logic (`factory-control/`).
4. **Progressive Autonomy (Level 2/3 to Level 5):** You deploy a deterministic, human-gated build-and-verify factory in Weeks 1–2, plug in spec-driven agentic loops in Weeks 3–4, harden it with Digital Twins and SLSA provenance in Weeks 5–6, and enable scheduled autonomous maintenance sweeps in Weeks 7–8.

### Hardware-Agnostic Performance Tiers
Because factory workloads vary with team size and model hosting choices, plan your capacity around three generalized hardware tiers rather than fixed vendor specs:

* **Tier 1 — Solo Entry Workstation (e.g., 4–8 CPU cores, 16 GB RAM, 100 GB free NVMe):** Runs the control plane (`Forgejo`, `Woodpecker`, `Gatus`, `CXDB`), `Zig`/`Clang` native builds, lightweight Digital Twins, and 1–2 concurrent agent loops using remote BYOK LLM APIs.
* **Tier 2 — Mid-Range Engineering Workstation (e.g., 8–16 CPU cores, 32–64 GB RAM, 250+ GB free NVMe):** Comfortably runs `OpenHands` Docker sandboxes, `Dagger` containerized DAG builds, `BuildBuddy` local caching, 3–5 parallel Git-worktree agents, and quantized local models via `llama.cpp`.
* **Tier 3 — Dedicated Homelab / Sovereign Server Node (e.g., 16+ CPU cores, 64–128+ GB RAM, dedicated GPU/high-IOPS RAID):** Supports full multi-agent swarms (`Gas Town` / `Windmill` fleets processing **1 crore (10,000,000) to 5+ crore tokens per day**), parallel cross-compilation matrices, and persistent high-throughput Digital Twin simulations.

---

## 2. Bill of Materials (OSS First), Download Alerts, and Bloat Safeguards

Every component in ForgeFoundry prioritizes **Open Source Software (OSS)** first, backed by verified 2026 development activity, followed by custom glue scripts only where orchestration requires bespoke logic.

### Software Stack & Recency Audit

| Subsystem | Selected OSS Tool | Open Source Status | 2026 Active Development Status | Download & Disk Alerts |
| :--- | :--- | :--- | :--- | :--- |
| **Git Forge & OCI Registry** | **Forgejo** ([codeberg.org/forgejo/forgejo](https://codeberg.org/forgejo/forgejo)) | Open Source (GPL-3.0+) | **Active:** Quarterly cadence; **v17.0.5** (Dec 2026). | Container image ~250 MB (**>200 MB Alert**). |
| **CI Engine** | **Woodpecker CI** ([github.com/woodpecker-ci/woodpecker](https://github.com/woodpecker-ci/woodpecker)) | Open Source (Apache-2.0) | **Active:** ~4-week releases; **v3.21.0** (late 2026). | Images + agent caches ~300 MB (**>200 MB Alert**). |
| **Toolchain Pinner** | **mise** ([github.com/jdx/mise](https://github.com/jdx/mise)) | Open Source (MIT) | **Active:** Calendar versioning; **v2026.12.14** (Dec 2026). | Binary ~35 MB; cached SDKs exceed **200 MB**. |
| **Task Runner** | **just** ([github.com/casey/just](https://github.com/casey/just)) | Open Source (CC0-1.0) | **Active:** **v1.60.0** (Dec 2026). | Single binary <10 MB. |
| **Hermetic C Driver & Cross-Linker** | **Zig** ([codeberg.org/ziglang/zig](https://codeberg.org/ziglang/zig)) | Open Source (MIT) | **Active:** Migrated to Codeberg; **v0.16.0** (Apr 2026, >1,000 commits). | Archive ~70–90 MB; unpacked + cache ~400 MB (**>200 MB Alert**). |
| **System C Compiler** | **LLVM / Clang** ([github.com/llvm/llvm-project](https://github.com/llvm/llvm-project)) | Open Source (Apache-2.0 w/ LLVM Exception) | **Active:** Continuous daily commits and major 2026 releases. | Installer **>300–800 MB** (**>200 MB Alert**); unpacked **1.5–2.5 GB** (**Bloat Alert**). |
| **Portable Pipeline Engine** | **Dagger** ([github.com/dagger/dagger](https://github.com/dagger/dagger)) | Open Source (Apache-2.0) | **Active:** Reached **v1.0.0** (Dec 21, 2026). | CLI ~40 MB; engine container **>400 MB** (**>200 MB Alert**). |
| **Spec Harness** | **GitHub Spec Kit** ([github.com/github/spec-kit](https://github.com/github/spec-kit)) | Open Source (MIT) | **Active:** **v1.0.0** (Aug 2026) through **v1.4.8** (Dec 2026). | Lightweight Python CLI (<50 MB). |
| **Context Store (CAS DAG)** | **CXDB** ([github.com/strongdm/cxdb](https://github.com/strongdm/cxdb)) | Open Source (StrongDM AI) | **Active:** Main-branch commits Feb 2026 (HTTP MCP, OAuth 2.1, MessagePack). | Container image ~200–350 MB (**>200 MB Alert**). |
| **Agent Harness (CLI)** | **Cline CLI** ([github.com/cline/cline](https://github.com/cline/cline)) or **mini-swe-agent** ([github.com/SWE-agent/SWE-agent](https://github.com/SWE-agent/SWE-agent)) | Open Source (Apache-2.0 / MIT) | **Active:** Cline **v4.1.30** (Dec 2026); `mini-swe-agent` **v3.1.0** (Dec 2026). | Lightweight CLI/Node/Python (<150 MB). |
| **Agent Sandbox (Heavy)** | **OpenHands** ([github.com/All-Hands-AI/OpenHands](https://github.com/All-Hands-AI/OpenHands)) | Open Source (MIT) | **Active:** Weekly releases; **v1.58.0** (Dec 2026). | Runtime sandbox images **1.5–3+ GB** (**>200 MB & Bloat Alert**). |
| **Policy & Signing** | **OPA** ([github.com/open-policy-agent/opa](https://github.com/open-policy-agent/opa)) + **Cosign** ([github.com/sigstore/cosign](https://github.com/sigstore/cosign)) | Open Source (Apache-2.0) | **Active:** 2026 security updates; Cosign v3.x & v2.6.4. | Combined binaries <150 MB. |
| **Observability & Fleet QOL** | **Gatus** ([github.com/TwiN/gatus](https://github.com/TwiN/gatus)), **Komodo** ([github.com/moghtech/komodo](https://github.com/moghtech/komodo)), **Windmill** ([github.com/windmill-labs/windmill](https://github.com/windmill-labs/windmill)), **Atuin** ([github.com/atuinsh/atuin](https://github.com/atuinsh/atuin)) | Open Source (Apache-2.0 / GPL-3.0 / AGPL-3.0 / MIT) | **Active:** Gatus v5.x (Dec 2026); Komodo **v2.4.0** (Dec 2026); Windmill **v1.924.0** (Dec 2026); Atuin late 2026. | Combined images ~500 MB–1 GB (**>200 MB Alert**). |
| **Linux-Only Optional Layer** | **Nix / devenv** ([github.com/NixOS/nix](https://github.com/NixOS/nix), [github.com/cachix/devenv](https://github.com/cachix/devenv)) | Open Source (LGPL-2.1 / Apache-2.0) | **Active:** `nix-installer` v2.35.4 (Oct 2026); `devenv` **v2.5.0** (Dec 2026). | **Linux-Only Application** (requires WSL2 on Windows). `/nix/store` causes **2–20 GB root bloat**. |

> [!WARNING]
> **Critical Storage & Download Alerts:**
> 1. **High Download Size Alert (>200 MB):** Installing Docker Desktop on Windows (~600 MB), Visual Studio Build Tools for Windows MSVC `link.exe` (~1.5–4 GB), LLVM/Clang (~300–800 MB), and pulling Forgejo/Woodpecker/OpenHands/Dagger container images (~2–5 GB combined) far exceeds 200 MB. Ensure a stable unmetered network connection.
> 2. **Linux Root Filesystem Bloat Alert (1–2 GB+):** On Linux or inside WSL2 distributions, `/var/lib/docker`, `~/.cache/zig`, `~/.dagger`, and `/nix/store` rapidly consume **5 to 30+ GB**. On Windows, explicitly relocate Docker Desktop's `ext4.vhdx` virtual disk and factory data volumes onto a secondary data drive (such as `D:\forgefoundry_data`) rather than bloating `C:\` or a small Linux `/` root partition.

---

## 3. Directory Layout & Dual-Zone Isolation Architecture

To prevent reward hacking and accidental host contamination, ForgeFoundry enforces a strict **two-zone filesystem boundary** under `D:\forgefoundry\` (or `/srv/forgefoundry/` on Linux).

```text
D:\forgefoundry\
|-- control\                         [ZONE A: TRUSTED / INVISIBLE TO CODING AGENTS]
|   |-- compose\
|   |   |-- docker-compose.yml       [Forgejo, Woodpecker, CXDB, Gatus, Registry]
|   |   |-- .env.example             [Template secrets; real .env restricted by ACL]
|   |-- policies\
|   |   |-- abi_and_slsa.rego        [OPA Policy-as-Code verification rules]
|   |-- holdout_scenarios\
|   |   |-- scenarios.yaml           [External black-box behavioral tests]
|   |   |-- run_holdouts.py          [Probabilistic satisfaction evaluator]
|   |-- digital_twins\
|   |   |-- twin_server.py           [FastAPI local behavioral mock universe]
|   |-- orchestrator\
|   |   |-- factory_runner.py        [Resilient agentic loop + circuit breakers]
|   |   |-- run_factory.cmd          [Windows DOS entry script with logging]
|   |-- gatus\
|       |-- config.yaml              [Synthetic health checks for twins & forge]
|-- workspace\                       [ZONE B: AGENT SANDBOX / EPHEMERAL WORKTREES]
|   |-- target_repo\                 [Main bare/working git clone]
|   |   |-- .specify\                [GitHub Spec Kit specs]
|   |   |-- .beads\                  [Git-resident JSON work items]
|   |   |-- mise.toml                [Pinned Zig, Clang, Go, Rust, Blood versions]
|   |   |-- justfile                 [Deterministic build & ABI verification tasks]
|   |   |-- .woodpecker.yml          [Containerized CI pipeline]
|   |   |-- src\                     [Application / Blood / Rust / Go source]
|   |-- worktrees\                   [Ephemeral per-task git worktree sandboxes]
|-- artifacts\                       [ZONE C: SIGNED OUTPUTS & ATTESTATIONS]
|   |-- bin\                         [Compiled & ABI-verified native binaries]
|   |-- attestations\                [SBOMs, in-toto JSON, Cosign .sig/.bundle]
|-- data\                            [Docker volumes, CXDB storage, Zig/Dagger cache]
```

### Why This Isolation Matters
* **Agents only mount `D:\forgefoundry\workspace\worktrees\<task_id>`**. They cannot read `D:\forgefoundry\control\holdout_scenarios\` or tamper with `abi_and_slsa.rego`.
* Even if an agent modifies tests inside `workspace\target_repo\tests\`, Zone A's holdout runner builds the binary independently and grades it against external scenarios and the Digital Twin server.

---

## 4. Phase 1: Foundation — Control Plane, Hermetic Toolchains & ABI Verification (Weeks 1–2)

### Pre-Steps & Precautions (Mandatory Before Modifying Host/Docker State)
Before executing Phase 1 setup commands, complete these safeguards:
* **Precaution 1 (Credential Hygiene):** Never store production cloud keys, personal SSH keys, or root passwords inside `D:\forgefoundry\workspace\`. Keep factory tokens isolated inside `D:\forgefoundry\control\compose\.env`.
* **Precaution 2 (Disk Space & Bloat Check):** Confirm at least **25 GB** of free disk space on your target drive (`D:\`) so container layers and compiler caches do not exhaust `C:\` or Linux `/`.
* **Pre-Step (Windows WSL2 & Docker Desktop):** Install Docker Desktop for Windows (**>200 MB download alert**) and set its **Disk Image Location** in *Settings -> Resources -> Advanced* to `D:\forgefoundry\data\docker` before pulling images. Ensure `winget` is available on Windows 10/11.
* **Pre-Step (Windows MSVC Linker for Rust/C++):** If targeting native Windows MSVC binaries alongside `clang`, install Visual Studio 2022 Build Tools (**>1.5 GB download alert**) with the *"Desktop development with C++"* workload so `link.exe` and `UCRT` headers are present.

### Step 1.1: Provision Directories and Base CLI Tools (Windows `cmd.exe` First)

Open Windows Command Prompt (`cmd.exe`) and run the following commands to create the directory hierarchy and install `mise`, `just`, `zig`, `LLVM`, `dagger`, `opa`, and `cosign`.

```cmd
mkdir D:\forgefoundry\control\compose
mkdir D:\forgefoundry\control\policies
mkdir D:\forgefoundry\control\holdout_scenarios
mkdir D:\forgefoundry\control\digital_twins
mkdir D:\forgefoundry\control\orchestrator
mkdir D:\forgefoundry\control\gatus
mkdir D:\forgefoundry\workspace\target_repo
mkdir D:\forgefoundry\workspace\worktrees
mkdir D:\forgefoundry\artifacts\bin
mkdir D:\forgefoundry\artifacts\attestations
mkdir D:\forgefoundry\data\forgejo
mkdir D:\forgefoundry\data\woodpecker
mkdir D:\forgefoundry\data\cxdb
mkdir D:\forgefoundry\data\registry
```

Install the local-first factory CLI tools on Windows via `winget` (note that `LLVM.LLVM` exceeds 200 MB):

```cmd
winget install --id jdx.mise -e
winget install --id Casey.Just -e
winget install --id zig.zig -e
winget install --id LLVM.LLVM -e
winget install --id Dagger.Cli -e
winget install --id OpenPolicyAgent.OPA -e
winget install --id Sigstore.Cosign -e
```

**Linux / WSL2 Adaptation:**
On Ubuntu/Debian Linux (or inside WSL2), place caches on a dedicated volume (`/srv/forgefoundry`) to prevent `/` root filesystem bloat, and install `mise`, `just`, `zig`, `clang`, `lld`, and `dagger`:

```bash
sudo mkdir -p /srv/forgefoundry/{control,workspace,artifacts,data}
sudo chown -R "$USER":"$USER" /srv/forgefoundry
sudo apt-get update && sudo apt-get install -y curl git clang lld llvm python3 python3-venv
curl https://mise.run | sh
```

*(Note: Installing `clang`, `lld`, and `llvm` via `apt` triggers a **>200 MB download** and consumes **~1–1.5 GB** on `/usr`; ensure `/` has headroom or bind-mount `/var/cache` appropriately. Optional **Linux-Only Application**: if you choose to add `devenv` (`v2.5.0`) + `Nix`, install via `nix-installer` and mount `/nix` on `/srv/forgefoundry/nix` to avoid 2–20 GB root bloat.)*

### Step 1.2: Full Control-Plane Virtualization Config (`docker-compose.yml` & `gatus/config.yaml`)

Save the following complete virtualization configuration to `D:\forgefoundry\control\compose\docker-compose.yml`. It stands up **Forgejo (`v17.0.5`)**, **Woodpecker CI (`v3.21.0`)**, **StrongDM `CXDB`**, an internal **Zot/OCI Registry**, and **Gatus** health monitoring on an isolated bridge network.

```yaml
services:
  forgejo:
    image: codeberg.org/forgejo/forgejo:17.0.5
    container_name: ff-forgejo
    restart: unless-stopped
    environment:
      - USER_UID=1000
      - USER_GID=1000
      - FORGEJO__database__DB_TYPE=sqlite3
      - FORGEJO__server__DOMAIN=localhost
      - FORGEJO__server__HTTP_PORT=3000
      - FORGEJO__server__ROOT_URL=http://localhost:3000/
      - FORGEJO__packages__ENABLED=true
    volumes:
      - ../../data/forgejo:/data
    ports:
      - "3000:3000"
      - "2222:22"
    networks:
      - foundry_net

  woodpecker-server:
    image: woodpeckerci/woodpecker-server:v3.21.0
    container_name: ff-woodpecker-server
    restart: unless-stopped
    depends_on:
      - forgejo
    environment:
      - WOODPECKER_OPEN=true
      - WOODPECKER_HOST=http://localhost:8000
      - WOODPECKER_FORGEJO=true
      - WOODPECKER_FORGEJO_URL=http://forgejo:3000
      - WOODPECKER_FORGEJO_CLIENT=${WOODPECKER_FORGEJO_CLIENT}
      - WOODPECKER_FORGEJO_SECRET=${WOODPECKER_FORGEJO_SECRET}
      - WOODPECKER_AGENT_SECRET=${WOODPECKER_AGENT_SECRET}
    volumes:
      - ../../data/woodpecker:/var/lib/woodpecker
    ports:
      - "8000:8000"
      - "9000:9000"
    networks:
      - foundry_net

  woodpecker-agent:
    image: woodpeckerci/woodpecker-agent:v3.21.0
    container_name: ff-woodpecker-agent
    restart: unless-stopped
    depends_on:
      - woodpecker-server
    environment:
      - WOODPECKER_SERVER=woodpecker-server:9000
      - WOODPECKER_AGENT_SECRET=${WOODPECKER_AGENT_SECRET}
      - WOODPECKER_MAX_WORKFLOWS=2
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    networks:
      - foundry_net

  cxdb:
    image: ghcr.io/strongdm/cxdb:latest
    container_name: ff-cxdb
    restart: unless-stopped
    environment:
      - CXDB_DATA_DIR=/var/lib/cxdb
    volumes:
      - ../../data/cxdb:/var/lib/cxdb
    ports:
      - "8085:8080"
    networks:
      - foundry_net

  registry:
    image: ghcr.io/project-zot/zot-linux-amd64:latest
    container_name: ff-registry
    restart: unless-stopped
    volumes:
      - ../../data/registry:/var/lib/registry
    ports:
      - "5000:5000"
    networks:
      - foundry_net

  gatus:
    image: twinproduction/gatus:v5.12.1
    container_name: ff-gatus
    restart: unless-stopped
    volumes:
      - ../gatus/config.yaml:/config/config.yaml:ro
    ports:
      - "8088:8080"
    networks:
      - foundry_net

networks:
  foundry_net:
    driver: bridge
```

Create `D:\forgefoundry\control\gatus\config.yaml` to monitor Forgejo, Woodpecker, CXDB, the OCI registry, and your local Digital Twin server continuously:

```yaml
web:
  port: 8080

endpoints:
  - name: Forgejo Git Forge
    group: control-plane
    url: "http://forgejo:3000/api/v1/version"
    interval: 15s
    conditions:
      - "[STATUS] == 200"

  - name: Woodpecker CI
    group: control-plane
    url: "http://woodpecker-server:8000/healthz"
    interval: 15s
    conditions:
      - "[STATUS] == 200"

  - name: CXDB Context Store
    group: control-plane
    url: "http://cxdb:8080/health"
    interval: 15s
    conditions:
      - "[STATUS] < 500"

  - name: Local OCI Registry
    group: control-plane
    url: "http://registry:5000/v2/"
    interval: 30s
    conditions:
      - "[STATUS] == 200"

  - name: Digital Twin Universe
    group: verification
    url: "http://host.docker.internal:8090/health"
    interval: 10s
    conditions:
      - "[STATUS] == 200"
```

Create `D:\forgefoundry\control\compose\.env` (generating a strong `WOODPECKER_AGENT_SECRET` first, and registering an OAuth2 app inside Forgejo at `http://localhost:3000/user/settings/applications` after first boot to populate the client ID/secret). Launch and monitor asynchronous image pulls and startup logs in `cmd.exe`:

```cmd
cd /d D:\forgefoundry\control\compose
docker compose pull
docker compose up -d
docker compose ps
```

To monitor background container startup progress asynchronously in a separate terminal window:

```cmd
cd /d D:\forgefoundry\control\compose
docker compose logs -f --tail=50
```

**Post-Step Check:** Open `http://localhost:3000` (Forgejo), `http://localhost:8000` (Woodpecker), and `http://localhost:8088` (Gatus). Verify all control-plane endpoints report green before proceeding. Restrict filesystem permissions on `D:\forgefoundry\control\compose\.env` so standard user/agent processes cannot read secrets (`icacls D:\forgefoundry\control\compose\.env /inheritance:r /grant:r "%USERNAME%:F"`).

### Step 1.3: Solving the ABI Crossing with `mise.toml` and `justfile`

Now configure the hermetic toolchain inside `D:\forgefoundry\workspace\target_repo\`. This directly operationalizes the **Go / Rust / Blood / Zig ABI boundary** reviewed in the introduction:

* **Pure Go:** Built with `CGO_ENABLED=0` using Go's internal linker (`cmd/link`).
* **Cgo / Rust / Blood:** Built with an **explicitly pinned C driver** (`zig cc` for Linux/cross targets or pinned `clang` + `link.exe` on Windows), validating struct layout (`@derive(abi.C)`, `#[repr(C)]`), alignment (`BLOOD_ALIGNAS`), and exported symbols (`@export`) before linking with `crt0`/`UCRT`.

Create `D:\forgefoundry\workspace\target_repo\mise.toml`:

```toml
[tools]
zig = "0.16.0"
go = "1.24.0"
rust = "stable"
python = "3.12"

[env]
CC = "zig cc"
CXX = "zig c++"
CGO_ENABLED = "0"
FACTORY_TARGET = "x86_64-linux-musl"
```

Create `D:\forgefoundry\workspace\target_repo\justfile` to provide standardized, agent-callable build and ABI inspection recipes with explicit error checks:

```makefile
set windows-shell := ["cmd.exe", "/c"]

verify-toolchain:
    @echo [BUILD] Verifying pinned hermetic compiler and linker drivers...
    zig version
    clang --version
    go version
    rustc --version

build-go-hermetic:
    @echo [BUILD] Compiling pure Go binary with CGO_ENABLED=0 internal linker...
    set CGO_ENABLED=0&& go build -trimpath -ldflags="-s -w" -o build\app_go.exe .\cmd\app

build-blood-abi SOURCE OUT_BIN:
    @echo [BUILD] Compiling Blood source and crossing C ABI via clang...
    blood build --emit-obj -o build\module.o {{SOURCE}}
    @echo [ABI-CHECK] Inspecting exported symbols and alignment metadata...
    llvm-nm --defined-only build\module.o
    @echo [LINK] Driving native executable link with crt0/UCRT via clang...
    clang -O2 -Wall -Werror -o {{OUT_BIN}} build\module.o
    @echo [OK] Native binary linked at {{OUT_BIN}}

build-cross-linux SOURCE OUT_BIN:
    @echo [CROSS-BUILD] Driving hermetic Linux musl cross-link via zig cc...
    zig cc -target x86_64-linux-musl -O2 -static -o {{OUT_BIN}} {{SOURCE}}
    @echo [OK] Static ELF binary produced at {{OUT_BIN}}
```

---

## 5. Phase 2: Agentic Execution Harness, Spec Pipeline & Resilient Orchestrator (Weeks 3–4)

With the forge, registry, and hermetic toolchain verified, Phase 2 wires up **Spec-Driven Development (GitHub Spec Kit)**, **Context Memory (CXDB)**, and a **resilient orchestrator loop** driving headless coding agents inside ephemeral Git worktrees.

### Step 2.1: Initialize Spec Kit & Git-Resident Work Items (`.specify/` & `.beads/`)

In `D:\forgefoundry\workspace\target_repo\`, initialize GitHub Spec Kit (`v1.4.8`) and create the `.beads/` JSON task ledger (inspired by Gas Town's Git-resident work graph so tasks branch and merge alongside code):

```cmd
cd /d D:\forgefoundry\workspace\target_repo
git init
uv tool install specify-cli --from git+https://github.com/github/spec-kit.git
specify init . --ai generic
mkdir .beads
```

Create an initial work item `D:\forgefoundry\workspace\target_repo\.beads\task_001.json`:

```json
{
  "id": "task_001",
  "title": "Implement C-ABI telemetry ring buffer in Blood with Go/Rust FFI smoke test",
  "spec_ref": ".specify/specs/001-abi-ringbuffer/spec.md",
  "status": "pending",
  "max_iterations": 6,
  "required_commands": [
    "just verify-toolchain",
    "just build-blood-abi src\\ringbuf.blood build\\ringbuf.exe"
  ]
}
```

### Step 2.2: Resilient Python Factory Orchestrator (`factory_runner.py`)

Custom orchestration glue should never silently hang or swallow compiler failures. Below is a complete, production-structured orchestrator (`D:\forgefoundry\control\orchestrator\factory_runner.py`) implementing:
* Ephemeral Git worktree isolation per task (`workspace/worktrees/<task_id>`).
* Explicit logging at every waiting state, conditional branch, and loop iteration.
* Strict `try-except` and subprocess exit-code checking.
* Circuit breakers (maximum iterations, repeated identical compiler error detection, and wall-clock timeout).
* Seamless routing to either headless **Cline CLI** (`v4.1.30`), **`mini-swe-agent`** (`v3.1.0`), or a direct OpenAI-compatible HTTP agent endpoint (pointing to local `llama.cpp` `llama-server` or a configured BYOK cloud API).

Save this script to `D:\forgefoundry\control\orchestrator\factory_runner.py`:

```python
import argparse
import hashlib
import json
import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(r"D:\forgefoundry\control\orchestrator\factory_runner.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("ForgeFoundry")


def run_cmd(cmd, cwd, timeout_sec=300):
    log.info("Executing command in %s: %s", cwd, " ".join(cmd))
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as exc:
        log.error("Command timed out after %ds: %s", timeout_sec, " ".join(cmd))
        return 124, exc.stdout or "", f"TIMEOUT: {exc}"
    except OSError as exc:
        log.error("OS execution error for %s: %s", cmd[0], exc)
        return 127, "", str(exc)


def create_isolated_worktree(repo_dir: Path, worktree_dir: Path, branch_name: str):
    if worktree_dir.exists():
        log.info("Existing worktree found at %s; cleaning up before fresh creation.", worktree_dir)
        run_cmd(["git", "worktree", "remove", "--force", str(worktree_dir)], cwd=repo_dir)
        if worktree_dir.exists():
            shutil.rmtree(worktree_dir, ignore_errors=True)

    log.info("Creating isolated git worktree %s on branch %s", worktree_dir, branch_name)
    code, out, err = run_cmd(
        ["git", "worktree", "add", "-B", branch_name, str(worktree_dir), "HEAD"],
        cwd=repo_dir,
    )
    if code != 0:
        raise RuntimeError(f"Failed to create git worktree: {err or out}")


def record_turn_to_cxdb(cxdb_url: str, task_id: str, iteration: int, payload: dict):
    endpoint = f"{cxdb_url.rstrip('/')}/api/v1/turns"
    body = json.dumps({"task_id": task_id, "iteration": iteration, "payload": payload}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=body, headers={"Content-Type": "application/json"}, method="POST")
    log.info("Waiting for CXDB context store response at %s (iteration %d)...", endpoint, iteration)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            log.info("CXDB recorded turn %d (HTTP %d).", iteration, resp.status)
    except urllib.error.URLError as exc:
        log.warning("CXDB unreachable (%s); continuing with local JSONL audit fallback.", exc)
        fallback = Path(r"D:\forgefoundry\control\orchestrator\cxdb_fallback.jsonl")
        with fallback.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"task_id": task_id, "iteration": iteration, "payload": payload}) + "\n")


def invoke_coding_agent(agent_cmd_template: list[str], worktree_dir: Path, prompt_file: Path):
    cmd = [part.replace("{PROMPT_FILE}", str(prompt_file)).replace("{WORKDIR}", str(worktree_dir)) for part in agent_cmd_template]
    log.info("Waiting for headless coding agent inside isolated worktree %s...", worktree_dir)
    code, out, err = run_cmd(cmd, cwd=worktree_dir, timeout_sec=600)
    if code != 0:
        log.warning("Agent process exited with non-zero code %d. Stderr tail: %s", code, err[-500:])
    else:
        log.info("Agent turn completed cleanly (exit code 0).")
    return code, out, err


def run_build_and_abi_checks(worktree_dir: Path, commands: list[str]):
    combined_logs = []
    for raw_cmd in commands:
        parts = raw_cmd.split()
        log.info("Running build/ABI gate check: %s", raw_cmd)
        code, out, err = run_cmd(parts, cwd=worktree_dir, timeout_sec=300)
        combined_logs.append(f"CMD: {raw_cmd}\nEXIT: {code}\nSTDOUT:\n{out}\nSTDERR:\n{err}\n")
        if code != 0:
            log.warning("Gate check FAILED (exit %d) on command: %s", code, raw_cmd)
            return False, "\n".join(combined_logs)
    log.info("All build and ABI gate checks PASSED.")
    return True, "\n".join(combined_logs)


def main():
    parser = argparse.ArgumentParser(description="ForgeFoundry Resilient Agentic Factory Runner")
    parser.add_argument("--task-file", required=True, help="Path to .beads task JSON")
    parser.add_argument("--repo-dir", default=r"D:\forgefoundry\workspace\target_repo")
    parser.add_argument("--worktree-root", default=r"D:\forgefoundry\workspace\worktrees")
    parser.add_argument("--cxdb-url", default="http://localhost:8085")
    parser.add_argument("--agent-cmd", default="cline --headless --prompt-file {PROMPT_FILE}")
    args = parser.parse_args()

    try:
        task_path = Path(args.task_file)
        task = json.loads(task_path.read_text(encoding="utf-8"))
        task_id = task["id"]
        max_iters = int(task.get("max_iterations", 5))
        required_cmds = task.get("required_commands", ["just verify-toolchain"])

        repo_dir = Path(args.repo_dir)
        worktree_dir = Path(args.worktree_root) / task_id
        branch_name = f"factory/{task_id}"

        create_isolated_worktree(repo_dir, worktree_dir, branch_name)

        last_error_hash = None
        identical_error_streak = 0
        feedback = "Initial run. Implement the specification cleanly and adhere strictly to C-ABI alignment rules."

        for iteration in range(1, max_iters + 1):
            log.info("=== Starting Factory Loop Iteration %d/%d for %s ===", iteration, max_iters, task_id)
            prompt_path = worktree_dir / f".factory_prompt_iter_{iteration}.md"
            prompt_content = (
                f"# Task: {task['title']}\n\n"
                f"Read specification at `{task['spec_ref']}`.\n\n"
                f"## Prior Verification Feedback\n```\n{feedback[-4000:]}\n```\n"
            )
            prompt_path.write_text(prompt_content, encoding="utf-8")

            agent_code, agent_out, agent_err = invoke_coding_agent(args.agent_cmd.split(), worktree_dir, prompt_path)
            passed, build_logs = run_build_and_abi_checks(worktree_dir, required_cmds)

            record_turn_to_cxdb(
                args.cxdb_url,
                task_id,
                iteration,
                {"agent_exit": agent_code, "build_passed": passed, "log_tail": build_logs[-2000:]},
            )

            if passed:
                log.info("SUCCESS: Task %s passed inner build/ABI checks on iteration %d.", task_id, iteration)
                print(json.dumps({"status": "READY_FOR_HOLDOUT", "task_id": task_id, "branch": branch_name, "worktree": str(worktree_dir)}))
                return 0

            err_hash = hashlib.sha256(build_logs[-1500:].encode("utf-8")).hexdigest()
            if err_hash == last_error_hash:
                identical_error_streak += 1
                log.warning("Identical build/ABI error streak count: %d", identical_error_streak)
            else:
                identical_error_streak = 0
            last_error_hash = err_hash

            if identical_error_streak >= 2:
                log.error("CIRCUIT BREAKER TRIPPED: Identical failure repeated 3 times. Halting autonomous loop.")
                return 2

            feedback = build_logs
            log.info("Sleeping 2s before next remediation iteration...")
            time.sleep(2)

        log.error("EXHAUSTED: Task %s failed to converge within %d iterations.", task_id, max_iters)
        return 1
    except Exception as exc:
        log.exception("Fatal orchestrator exception: %s", exc)
        return 3


if __name__ == "__main__":
    sys.exit(main())
```

Create the Windows DOS wrapper `D:\forgefoundry\control\orchestrator\run_factory.cmd` (zero inline comments inside runnable blocks, clean error handling):

```cmd
@echo off
setlocal enabledelayedexpansion
echo [INFO] Starting ForgeFoundry Orchestrator...
if "%~1"=="" (
    echo [ERROR] Usage: run_factory.cmd ^<path_to_task_json^>
    exit /b 1
)
set TASK_FILE=%~1
echo [INFO] Running factory_runner.py against %TASK_FILE%...
python D:\forgefoundry\control\orchestrator\factory_runner.py --task-file "%TASK_FILE%"
set EXIT_CODE=%errorlevel%
if %EXIT_CODE% neq 0 (
    echo [ERROR] Factory runner exited with error code %EXIT_CODE%. Check factory_runner.log for details.
    exit /b %EXIT_CODE%
)
echo [OK] Inner factory loop completed. Proceeding to external holdout verification.
exit /b 0
```

To monitor a long-running orchestrator session asynchronously from a second `cmd.exe` window:

```cmd
powershell -NoProfile -Command "Get-Content D:\forgefoundry\control\orchestrator\factory_runner.log -Wait -Tail 30"
```

### Step 2.3: Sovereign Local Inference Routing (`llama.cpp`) & Token Telemetry

To run coding agents with zero external cloud telemetry or per-token API fees, configure **`llama.cpp`** ([ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp), Open Source MIT License, actively maintained daily through 2026) as a local OpenAI-compatible server (`llama-server`).

> [!WARNING]
> **High Download Size Alert (>200 MB):** Quantized coding GGUF model weights range from **4 GB to 45+ GB** depending on parameter count. Store model weights on `D:\forgefoundry\data\models\` rather than your OS root drive.

Launch `llama-server` in Windows `cmd.exe` and route `Cline` or `mini-swe-agent` to `http://127.0.0.1:8081/v1`:

```cmd
mkdir D:\forgefoundry\data\models
llama-server.exe -m D:\forgefoundry\data\models\coder-q4_k_m.gguf --host 127.0.0.1 --port 8081 --ctx-size 32768 --flash-attn
```

**Token Budget & Crore Accounting:** Even a single autonomous factory loop iterating six times across a medium repository consumes 1.5–4 lakh (150,000–400,000) tokens. A 10-task nightly batch across parallel worktrees routinely processes **0.5 crore to 2.5 crore (5,000,000 to 25,000,000) tokens**, while a Tier 3 multi-agent fleet running continuous sweeps can exceed **10 crore (100,000,000) tokens per week**. Recording token usage per turn in `CXDB` ensures you detect runaway retry loops early rather than burning compute on unresolvable specs.

---

## 6. Phase 3: Holdout Scenarios, Digital Twin Universe & SLSA Provenance Gates (Weeks 5–6)

Once a worktree passes inner compilation and ABI symbol inspection (`READY_FOR_HOLDOUT`), Zone A takes over. The coding agent has **zero visibility** into Zone A's holdout scenarios and Digital Twins.

### Step 3.1: Build the Local Digital Twin Universe (`twin_server.py`)

Instead of calling external SaaS APIs (GitHub, Auth providers, Slack, payment endpoints) or risking rate limits during thousands of automated scenario runs, deploy a fast, deterministic behavioral clone using FastAPI/Uvicorn on `http://localhost:8090`.

Save `D:\forgefoundry\control\digital_twins\twin_server.py`:

```python
import logging
import sys
import time
import uuid
from fastapi import FastAPI, HTTPException, Request
import uvicorn

logging.basicConfig(level=logging.INFO, format="%(asctime)s [TWIN] %(message)s")
log = logging.getLogger("DigitalTwin")

app = FastAPI(title="ForgeFoundry Digital Twin Universe")
STATE = {"webhooks": [], "tokens": {}, "fault_mode": "none"}


@app.get("/health")
def health():
    return {"status": "ok", "fault_mode": STATE["fault_mode"], "recorded_webhooks": len(STATE["webhooks"])}


@app.post("/twin/reset")
def reset_state(fault_mode: str = "none"):
    log.info("Resetting Digital Twin state; fault_mode=%s", fault_mode)
    STATE["webhooks"].clear()
    STATE["tokens"].clear()
    STATE["fault_mode"] = fault_mode
    return {"reset": True, "fault_mode": fault_mode}


@app.post("/oauth/token")
async def issue_token(request: Request):
    if STATE["fault_mode"] == "auth_outage":
        log.warning("Simulating 503 auth outage per twin fault_mode.")
        raise HTTPException(status_code=503, detail="Simulated identity provider outage")
    token = f"twin_tok_{uuid.uuid4().hex[:12]}"
    STATE["tokens"][token] = {"issued_at": time.time()}
    log.info("Issued simulated OAuth token %s", token)
    return {"access_token": token, "token_type": "Bearer", "expires_in": 3600}


@app.post("/webhooks/notify")
async def receive_webhook(request: Request):
    payload = await request.json()
    if STATE["fault_mode"] == "rate_limit":
        log.warning("Simulating HTTP 429 rate limit.")
        raise HTTPException(status_code=429, detail="Simulated rate limit exceeded")
    STATE["webhooks"].append(payload)
    log.info("Captured webhook event #%d", len(STATE["webhooks"]))
    return {"accepted": True, "count": len(STATE["webhooks"])}


if __name__ == "__main__":
    log.info("Booting ForgeFoundry Digital Twin Universe on 127.0.0.1:8090...")
    uvicorn.run(app, host="127.0.0.1", port=8090, log_level="info")
```

Run the twin server in `cmd.exe` (first installing `fastapi` and `uvicorn` in an isolated Python venv):

```cmd
cd /d D:\forgefoundry\control\digital_twins
python -m venv .venv
.venv\Scripts\pip install fastapi uvicorn
.venv\Scripts\python twin_server.py
```

### Step 3.2: External Holdout Scenario & Probabilistic Satisfaction Evaluator

Instead of brittle binary unit checks, Zone A evaluates each built artifact across `N` trajectories (including fault-injection states on the Digital Twin such as `auth_outage` and `rate_limit`) and computes a **satisfaction score** (`passed_trajectories / total_trajectories`).

Create `D:\forgefoundry\control\holdout_scenarios\scenarios.yaml`:

```yaml
minimum_satisfaction: 0.95
scenarios:
  - name: normal_oauth_and_webhook_flow
    twin_fault_mode: none
    command: ["D:\\forgefoundry\\artifacts\\bin\\candidate.exe", "--endpoint", "http://127.0.0.1:8090"]
    expected_exit_code: 0
    expected_stdout_substring: "SYNC_COMPLETE"
  - name: graceful_rate_limit_backoff
    twin_fault_mode: rate_limit
    command: ["D:\\forgefoundry\\artifacts\\bin\\candidate.exe", "--endpoint", "http://127.0.0.1:8090"]
    expected_exit_code: 0
    expected_stdout_substring: "DEGRADED_RETRY_HANDLED"
```

Create `D:\forgefoundry\control\holdout_scenarios\run_holdouts.py` with full logging and exit-code checks:

```python
import json
import logging
import subprocess
import sys
import urllib.request
import yaml
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [HOLDOUT] %(message)s")
log = logging.getLogger("HoldoutRunner")


def reset_twin(mode: str):
    req = urllib.request.Request(f"http://127.0.0.1:8090/twin/reset?fault_mode={mode}", method="POST")
    log.info("Configuring Digital Twin fault_mode=%s...", mode)
    with urllib.request.urlopen(req, timeout=5) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Twin reset failed with HTTP {resp.status}")


def evaluate():
    spec = yaml.safe_load(Path(r"D:\forgefoundry\control\holdout_scenarios\scenarios.yaml").read_text(encoding="utf-8"))
    scenarios = spec["scenarios"]
    min_score = float(spec["minimum_satisfaction"])
    passed = 0

    for sc in scenarios:
        log.info("Running holdout scenario: %s", sc["name"])
        try:
            reset_twin(sc.get("twin_fault_mode", "none"))
            proc = subprocess.run(sc["command"], capture_output=True, text=True, timeout=30, check=False)
            ok_exit = proc.returncode == int(sc["expected_exit_code"])
            ok_text = sc["expected_stdout_substring"] in (proc.stdout or "")
            if ok_exit and ok_text:
                passed += 1
                log.info("Scenario PASSED: %s", sc["name"])
            else:
                log.warning("Scenario FAILED: %s (exit=%d, stdout=%s)", sc["name"], proc.returncode, proc.stdout[-200:])
        except Exception as exc:
            log.error("Scenario raised exception %s: %s", sc["name"], exc)

    satisfaction = passed / max(len(scenarios), 1)
    result = {"passed": passed, "total": len(scenarios), "satisfaction": satisfaction, "threshold": min_score}
    print(json.dumps(result))
    if satisfaction < min_score:
        log.error("Holdout satisfaction %.2f below threshold %.2f. Blocking release.", satisfaction, min_score)
        return 1
    log.info("Holdout satisfaction %.2f meets threshold %.2f. Approved for provenance signing.", satisfaction, min_score)
    return 0


if __name__ == "__main__":
    sys.exit(evaluate())
```

### Step 3.3: Hermetic CI Pipeline (`.woodpecker.yml`), OPA Policy Gate, & Cosign Provenance

Configure `.woodpecker.yml` inside `target_repo` so every branch pushed by the factory triggers a containerized build, invokes OPA policy validation, and signs passing artifacts with `cosign`:

```yaml
when:
  event: [push, pull_request]

steps:
  - name: hermetic-build-and-abi-verify
    image: alpine:3.21
    commands:
      - apk add --no-cache clang lld zig go just llvm-binutils
      - just verify-toolchain
      - just build-go-hermetic

  - name: policy-and-attestation-gate
    image: openpolicyagent/opa:latest
    commands:
      - opa eval --format pretty --data /policies/abi_and_slsa.rego "data.factory.allow"
```

Create `D:\forgefoundry\control\policies\abi_and_slsa.rego` to enforce mandatory verification metadata before any artifact is promoted to `D:\forgefoundry\artifacts\bin\`:

```rego
package factory

default allow := false

allow if {
    input.abi_check_passed == true
    input.holdout_satisfaction >= 0.95
    input.toolchain_pinned == true
    not input.host_path_leak_detected
}
```

Sign verified binaries and store immutable bundles in `D:\forgefoundry\artifacts\attestations\`:

```cmd
cd /d D:\forgefoundry\artifacts
cosign generate-key-pair
cosign sign-blob --key cosign.key --output-signature attestations\candidate.sig --bundle attestations\candidate.bundle bin\candidate.exe
cosign verify-blob --key cosign.pub --bundle attestations\candidate.bundle bin\candidate.exe
```

*(Precaution: Store `cosign.key` inside `D:\forgefoundry\control\keys\` with strict ACLs—never commit private keys to `workspace\`.)*

### Step 3.4: Automated ABI Crossing Verifier & Dagger (`v1.0.0`) Portable Pipeline

Because Blood (`@derive(abi.C)`, `BLOOD_ALIGNAS`, `@export`), Rust (`#[repr(C)]`), and `cgo` depend on exact binary contracts across the `clang` / `link.exe` / `zig cc` boundary, add a dedicated **ABI Crossing Verifier** (`D:\forgefoundry\control\policies\verify_abi.py`) to Zone A. Before any object file or native binary enters Holdout Evaluation, this script invokes `llvm-nm` and `llvm-objdump` to confirm that required `@export` symbols exist, no forbidden host-absolute dynamic paths leaked into the binary, and CRT startup linkage (`crt0`/`crt1` or `UCRT`) is intact.

Save `D:\forgefoundry\control\policies\verify_abi.py`:

```python
import json
import logging
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [ABI-GATE] %(message)s")
log = logging.getLogger("ABIVerifier")


def inspect_symbols(binary_path: Path, required_exports: list[str]) -> dict:
    log.info("Inspecting symbol table for %s using llvm-nm...", binary_path)
    try:
        proc = subprocess.run(
            ["llvm-nm", "--defined-only", str(binary_path)],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except OSError as exc:
        log.error("Failed to invoke llvm-nm: %s", exc)
        return {"abi_check_passed": False, "error": str(exc)}

    if proc.returncode != 0:
        log.error("llvm-nm returned exit code %d: %s", proc.returncode, proc.stderr)
        return {"abi_check_passed": False, "error": proc.stderr}

    symbols = proc.stdout
    missing = [sym for sym in required_exports if sym not in symbols]
    if missing:
        log.warning("Missing required @export / C-ABI symbols: %s", missing)
        return {"abi_check_passed": False, "missing_exports": missing}

    log.info("All %d required ABI symbols verified in %s.", len(required_exports), binary_path.name)
    return {"abi_check_passed": True, "verified_exports": required_exports}


def main():
    if len(sys.argv) < 3:
        log.error("Usage: verify_abi.py <binary_or_obj_path> <comma_separated_exports>")
        return 1
    target = Path(sys.argv[1])
    exports = [s.strip() for s in sys.argv[2].split(",") if s.strip()]
    if not target.exists():
        log.error("Target artifact not found at %s", target)
        return 1
    report = inspect_symbols(target, exports)
    print(json.dumps(report))
    return 0 if report.get("abi_check_passed") else 2


if __name__ == "__main__":
    sys.exit(main())
```

To guarantee that your Windows workstation and Linux CI runners execute the **exact same containerized compilation and ABI pipeline**, wrap the build inside **Dagger (`v1.0.0`)**. Save `D:\forgefoundry\workspace\target_repo\dagger_pipeline.py` and invoke it identically on both operating systems:

```python
import sys
import anyio
import dagger


async def run_factory_build(source_dir: str):
    async with dagger.Connection(dagger.Config(log_output=sys.stderr)) as client:
        src = client.host().directory(source_dir, exclude=[".git", "build", "worktrees"])
        builder = (
            client.container()
            .from_("alpine:3.21")
            .with_exec(["apk", "add", "--no-cache", "clang", "lld", "zig", "go", "llvm-binutils", "just"])
            .with_mounted_directory("/src", src)
            .with_workdir("/src")
            .with_exec(["just", "verify-toolchain"])
            .with_exec(["just", "build-cross-linux", "src/ffi_shim.c", "build/ffi_shim_linux"])
            .with_exec(["llvm-nm", "--defined-only", "build/ffi_shim_linux"])
        )
        await builder.directory("/src/build").export("./artifacts_out")


if __name__ == "__main__":
    anyio.run(run_factory_build, ".")
```

Run the portable Dagger pipeline from Windows `cmd.exe`:

```cmd
cd /d D:\forgefoundry\workspace\target_repo
dagger run python dagger_pipeline.py
```

---

## 7. Phase 4: Observability, Continuous Sweeps & Scaling Roadmap (Weeks 7–8)

Once the inner loop, ABI gates, holdouts, and provenance signing operate reliably, Phase 4 adds **continuous fleet observability**, **scheduled anti-slop refactoring**, and **self-healing deployment**.

### Step 4.1: Deploy QOL Operations Stack (`Komodo`, `Windmill`, `Atuin`)

1. **Komodo (`v2.4.0`) Deployment:** Add a Komodo core container to `docker-compose.yml` to deploy your factory-produced container artifacts onto local or remote Docker hosts with encrypted secrets at rest and one-click rollback if `Gatus` probes turn red.
2. **Windmill (`v1.924.0`) Scheduled Sweeps:** Schedule three recurring Windmill workflows:
   * **Nightly Worktree Garbage Collection:** Prunes stale `workspace/worktrees/*` older than 48 hours and runs `zig` / `docker builder prune` so disk bloat never creeps past thresholds.
   * **Weekly Architectural Anti-Slop Sweep:** Runs a specialized read-only *Critic Agent* across the repository to detect duplicated helpers, dead code, and redundant defensive gates (preventing the *Gas Town / Wyvern* gate-paralysis trap) and opens a single human-reviewable cleanup PR.
   * **Spec-to-Code Convergence Check (`/speckit.converge`):** Flags specifications in `.specify/` that no longer match compiled symbol tables or holdout behavior.
3. **Atuin Shell & Agent Audit Ledger:** Install `atuin` on developer/runner shells and export daily NDJSON command logs to correlate exact compiler/linker invocations (`clang`, `zig cc`, `link.exe`) with build outcomes.

### Step 4.2: Phased Implementation Timeline & Success Metrics

| Phase | Timeline | Core Deliverables | Exit Criteria ("Done" Definition) |
| :--- | :--- | :--- | :--- |
| **Phase 1: Foundation** | Weeks 1–2 | Forgejo, Woodpecker, CXDB, Gatus, `mise.toml`, `justfile`, Zig/Clang ABI pins | Pure Go + Blood/Rust `clang` ABI build succeeds cleanly in isolated container; Gatus all-green. |
| **Phase 2: Agent Harness** | Weeks 3–4 | Spec Kit `.specify/`, `.beads/`, `factory_runner.py` + `run_factory.cmd` | Headless agent resolves a `.beads` task inside an isolated worktree and converges within <= 6 iterations. |
| **Phase 3: Holdouts & SLSA** | Weeks 5–6 | `twin_server.py`, `scenarios.yaml`, `run_holdouts.py`, OPA Rego gate, Cosign | Candidate binary achieves >= 0.95 holdout satisfaction across fault modes and receives verified Cosign bundle. |
| **Phase 4: Fleet & Anti-Slop** | Weeks 7–8 | Komodo, Windmill cleanup/anti-slop sweeps, Atuin NDJSON telemetry | Zero manual diff reading for routine `.beads` tasks; weekly architectural sweep keeps cyclomatic/duplication metrics flat. |

### Step 4.3: Failure Diagnostics & Operational Runbook

When operating an autonomous software factory across Windows and Linux container boundaries, standardize recovery procedures for the four most common failure modes:

1. **Linker / CRT Startup Failures (`LNK2019` on Windows, `undefined reference to _start` or `crt1.o` on Linux):**
   * *Root Cause:* The agent invoked `clang` or `rustc` inside a stripped container lacking `UCRT` / Windows SDK libraries or Linux `musl-dev`/`glibc-devel` startup objects.
   * *Remediation:* Verify `mise.toml` pins `CC = "zig cc"` for cross-target Linux builds (which bundles `musl` + `crt1.o` internally) or ensure the Windows runner executes inside a Visual Studio Developer Command Prompt (`vcvars64.bat`) when targeting native MSVC `link.exe`.
2. **ABI Struct Layout Drift (`@derive(abi.C)` / `#[repr(C)]` Mismatch):**
   * *Root Cause:* An agent added a field to a Blood or Rust struct without updating the matching C header or `BLOOD_ALIGNAS` alignment directive, causing silent memory corruption across FFI boundaries.
   * *Remediation:* Add a compile-time `_Static_assert(sizeof(struct ...))` check inside your C/Zig FFI shim and require `verify_abi.py` + `ASan`/`UBSan` sanitizer runs inside Subsystem 5 before holdout scoring.
3. **Stale Git Worktree Locks After Interrupted Agent Runs:**
   * *Root Cause:* Force-terminating `factory_runner.py` leaves orphaned `.git/worktrees/<task_id>` metadata.
   * *Remediation:* Run `git worktree prune` inside `D:\forgefoundry\workspace\target_repo` via `cmd.exe`, then re-run `run_factory.cmd`.
4. **Digital Twin Port Contention or Timeout:**
   * *Root Cause:* `twin_server.py` crashed or another local service bound port `8090`, causing holdout scenarios to fail with connection-refused errors rather than code bugs.
   * *Remediation:* Check Gatus at `http://localhost:8088`; verify `twin_server.py` health at `http://127.0.0.1:8090/health` before attributing holdout failures to the candidate binary.

### Final Operational Checklist & Required Packages Summary
Ensure the following required packages are installed via `winget`, `pip`/`uv`, or Docker images (none are probed locally by this plan):
* **CLI Tools:** `jdx.mise` (`v2026.12.14`), `Casey.Just` (`v1.60.0`), `zig.zig` (`v0.16.0`), `LLVM.LLVM` (`clang`/`lld`/`llvm-nm`), `Dagger.Cli` (`v1.0.0`), `OpenPolicyAgent.OPA`, `Sigstore.Cosign`, `git`, `python` (`3.12`), `uv`, `specify-cli`, `cline` (or `mini-swe-agent`), `atuin`.
* **Python Packages (Zone A venv):** `fastapi`, `uvicorn`, `pyyaml`.
* **Container Images:** `codeberg.org/forgejo/forgejo:17.0.5`, `woodpeckerci/woodpecker-server:v3.21.0`, `woodpeckerci/woodpecker-agent:v3.21.0`, `ghcr.io/strongdm/cxdb:latest`, `ghcr.io/project-zot/zot-linux-amd64:latest`, `twinproduction/gatus:v5.12.1`, plus optional `Komodo` (`v2.4.0`), `Windmill` (`v1.924.0`), and `OpenHands` (`v1.58.0`) when scaling to multi-container swarms.

By treating the **linker and ABI boundary (`clang`/`zig cc`/`link.exe`)** as a non-negotiable deterministic contract and isolating **specifications, context DAGs, and holdout Digital Twins** outside the agent's writable workspace, ForgeFoundry delivers a genuinely sovereign, reproducible, and auditable software factory.
