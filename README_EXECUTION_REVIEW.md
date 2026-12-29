# MedOrchestrix AI (HospitalOS) — Execution Review Release Guide

## What Is Included

1. **Backend Modules (`backend/app/`)**
   - `routers/inventory.py` — Inventory alerts, items, suppliers, and purchase orders with automatic `> ₹50,000` HITL approval request creation (`approval_requests`).
   - `routers/approvals.py` — Pending HITL approval queue, approve/reject decisions with audit logging, and `SELF_ONLY`-enforced patient billing invoices (`billing_invoices`).
   - `services/rag.py` & `routers/knowledge.py` — Hybrid BM25 + Character N-gram (3–5) TF-IDF Reciprocal Rank Fusion ($k=60$) with calibrated CRAG confidence-gated abstention and in-memory caching over `hospital_policies_sops` (with local Markdown fallback).
   - `services/numeric_verifier.py` — Post-Generation Deterministic Numeric Verifier that extracts numerical values from generated clinical/operational answers and verifies them against live SQL tool outputs.
   - `services/orchestrator.py` & `routers/chat.py` — Multi-agent orchestrator (`POST /api/v1/chat`) spanning all 8 RBAC roles and 7 specialist agents with deterministic `<1 ms` pre-tool access control, SOP citations, and HITL gating.
   - `eval/benchmark_queries.json`, `eval/run_benchmark.py`, `routers/eval.py` — 36-query automated `B0–B3` ablation suite (`GET /api/v1/eval/summary`, `POST /api/v1/eval/run`).
   - `main.py` — Registers all 11 API routers.

2. **Responsive Clinical Frontend (`frontend/`)**
   - Vite 5 + React 18 + Tailwind CSS 3 + `lucide-react` single-page app covering all 8 roles (`SUPER_ADMIN`, `DOCTOR`, `NURSE`, `PHARMACIST`, `LAB_TECH`, `RECEPTIONIST`, `INVENTORY_MANAGER`, `PATIENT`).
   - 5 role-aware workspaces: AI Console, Ops Command Center, Clinical Workbench, Pharmacy & Inventory Hub, and Governance & Benchmarks.

## Quick Start on macOS

### 1. Extract into Your Repository
```bash
cd ~/path/to/Med_Orchestrix_AI
git checkout main && git pull origin main
git checkout -b feat/complete-hospitalos-v1
unzip -o ~/Downloads/MedOrchestrix_Complete_Release.zip -d .
chmod +x apply_commits_mac.sh
./apply_commits_mac.sh
git push -u origin feat/complete-hospitalos-v1
```

### 2. Run the FastAPI Backend
```bash
cd backend
uv run uvicorn app.main:app --reload --port 8000
```

### 3. Run the Automated B0–B3 Benchmark Suite
```bash
cd backend
uv run python -m app.eval.run_benchmark
```

### 4. Run the Vite + React Frontend
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
