# Conditional Public Recovery Contracts in a High-Productivity Economy (`SwingSimV6`)

**Second-Order Anti-Arbitrage Design, Constitutional Firewalls, and Multi-Agent Stochastic Simulation**

[![SSRN](https://img.shields.io/badge/SSRN-7892740-1B365D)](https://ssrn.com/abstract=7892740)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0000--4502--7520-A6CE39)](https://orcid.org/0009-0000-4502-7520)
[![Sister Paper](https://img.shields.io/badge/SSRN_Sister_Paper-7893565-0B3D91)](https://ssrn.com/abstract=7893565)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB)](./swingsim_v6_replication.py)

**Author:** Zibo Liu (刘子博), Independent Researcher  
**SSRN Working Paper:** [https://ssrn.com/abstract=7892740](https://ssrn.com/abstract=7892740) (`Abstract ID: 7892740`)  
**Sister Paper (Micro Behavioral Layer):** [`SSRN 7893565`](https://ssrn.com/abstract=7893565) | [GitHub Repo](https://github.com/6zbSamuel/Post_Scarcity_Human_Motivation_Zibo_Liu)  
**JEL Classification:** `G33`, `D82`, `H81`, `L51`, `O33`

---

## Overview

In an AI-driven high-productivity economy, corporate distress resolution faces an acute institutional deadlock between value-destroying fire-sale liquidations (Chapter 7 style) and moral-hazard-inducing soft bailouts. This repository provides the full working paper (English & Chinese editions) and the **100% reproducible Python stochastic state-transition simulation (`SwingSimV6`)** for the **Swing Institution**—a self-financing conditional public recovery contract fortified against both first-order fraud and counter-intuitive second-order strategic backlashes.

![State-Transition Architecture and Constitutional Firewalls](./figures_en/fig1_architecture_en.png)

### Key Institutional Innovations Tested in `SwingSimV6`
1. **Market-Based Zombie Screening + Macro Tsunami Valve:** Combines a non-artificial network-specificity gate ($\theta_i \ge 0.35$, audited against deliberate proprietary lock-in) with a **25% *pari passu* private Debtor-in-Possession (DIP) co-investment filter** that dynamically switches to a 10% emergency syndicate threshold during correlated macro tsunamis.
2. **Judgment-Proof Incentive Compatibility:** Incorporates bounded attachable personal wealth ($W_i^{\text{cap}}$) and correlated IP obsolescence, restoring strict incentive compatibility via **50/50 tranched disbursements, liquidation-discounted collateral escrow, and Stage-2 mid-term freeze triggers**.
3. **Procedural Safe Harbor & Senior Bank Carve-Outs:** Eliminates bureaucratic blame-avoidance paralysis while protecting pre-existing perfected bank liens to prevent pre-emptive commercial credit runs.
4. **Preventing State Balance-Sheet Capture & Chronic Stagnation:** Enforces Competitive Restraint Covenants (banning subsidized below-cost price dumping), a **One-Strike 18-Month Hard Sunset** (zero administrative rollover), and a **Constitutional Regulatory-Fiscal Firewall** separating the passive recovery trust from industry licensing regulators.

---

## Empirical Benchmark (`N = 600` Firms, `T = 50` Periods, `20` Paired CRN Seeds)

![Public Fund Sustainability and TFP Evolution](./figures_en/fig2_trajectories_en.png)

| Institutional Regime | Supported Recovery | Fiscal Net Return | Honest Compliance | Friction Opt-Out | Pool Exhaustion | Total Social Cost | Period-50 TFP Index | Ending Fund Pool |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Group A: Pure Liquidation** | 0.0% | +0.0% | — | 100.0% | 0.0% | **39.0%** | 1.208 | 100.0% |
| **Group B: Fixed Soft Bailout** | 20.4% | -42.6% | 0.0% | 0.0% | 71.2% | **50.5%** | 1.125 | 0.1% (Depleted) |
| **Group C: Equity Dilution Only** | 20.5% | -38.9% | 0.0% | 0.0% | 67.2% | **51.2%** | 1.121 | 0.2% (Depleted) |
| **Group D: 1st-Order Anti-Fraud** | 37.9% | -7.7% | 6.9% | 5.1% | 3.6% | **43.5%** | **1.039 (Calcified)** | 48.7% |
| **Group E: Full V6 Architecture** | **88.5%** | **+25.4%** | **100.0%** | **2.3%** | **0.0%** | **13.4%** | **1.299 (Highest)** | **152.6%** |

![Single-Factor Module Ablation](./figures_en/fig4_ablation_en.png)
![Sensitivity Stress Tests H1-H3](./figures_en/fig3_hypotheses_en.png)

---

## Quick Replication

```bash
pip install numpy matplotlib
python swingsim_v6_replication.py
```

Running `swingsim_v6_replication.py` reproduces all 20-seed paired Monte Carlo benchmarks, single-factor ablations (`E0`–`E5`), sensitivity curves (`H1`–`H3`), and outputs `experiment_results.json` in ~14 seconds.

---

## Repository Structure

- [`Conditional_Public_Recovery_Contracts_Zibo_Liu_SSRN.pdf`](./Conditional_Public_Recovery_Contracts_Zibo_Liu_SSRN.pdf) — Full 13-page English working paper (as archived on SSRN).
- [`Conditional_Public_Recovery_Contracts_Zibo_Liu_SSRN.docx`](./Conditional_Public_Recovery_Contracts_Zibo_Liu_SSRN.docx) — Editable English manuscript with native OMML equations.
- [`高生产力经济下的有条件恢复契约_刘子博_投稿终稿.docx`](./高生产力经济下的有条件恢复契约_刘子博_投稿终稿.docx) — Full Chinese academic manuscript.
- [`swingsim_v6_replication.py`](./swingsim_v6_replication.py) — Self-contained Python simulation & plotting engine (`SwingSimV6`).
- [`experiment_results.json`](./experiment_results.json) — Raw 20-seed benchmark & ablation summary statistics.
- [`figures_en/`](./figures_en/) & [`figures/`](./figures/) — 300-DPI publication figures (English & Chinese).

---

## Citation (BibTeX)

```bibtex
@article{liu2027conditional,
  title   = {Conditional Public Recovery Contracts in a High-Productivity Economy: Second-Order Anti-Arbitrage Design, Constitutional Firewalls, and Stochastic Simulation},
  author  = {Liu, Zibo},
  journal = {SSRN Electronic Journal},
  year    = {2027},
  note    = {SSRN Working Paper No. 7892740},
  url     = {https://ssrn.com/abstract=7892740}
}
```

---

## Research Integrity & Generative AI Disclosure

In accordance with Elsevier / SSRN / COPE transparency guidelines, during the preparation of this work the author used **Google Antigravity (powered by Google Gemini)** strictly as a technical research assistant for: (1) mathematical formalization and Word OMML equation typesetting; (2) Python simulation and plotting implementation (`SwingSimV6`); (3) bibliographic metadata cross-verification; and (4) Chinese-to-English academic translation and stylistic refinement. All core theoretical constructs—including the foundational *Swing Institution* philosophy, exogenous UBI decoupling premise, diagnosis of first-order fraud and second-order backlashes (state balance-sheet capture, pre-emptive bank runs, shadow round-tripping, bureaucratic blame-avoidance paralysis), and the constitutional firewall closed-loop architecture—originate **100% from the human author (Zibo Liu)**. The author reviewed, audited, and edited all equations, simulation code, data outputs, and references, and takes full responsibility for the publication.

---

## 中文简介

本仓库收录了**刘子博（Zibo Liu）**关于《高生产力经济下的有条件恢复契约：“摇摆制度”的逻辑修订、二阶防套利设计与仿真检验》的中英文完整论文终稿及 **SwingSimV6 多主体随机状态转移仿真复现代码**。研究在个人层外生社会安全网（UBI）剥离“保人”与“保企业外壳”的前提下，系统解决了公共破产重整契约中的哈耶克定价盲区、有限责任“执行不能”（Judgment-Proof）欺诈掏空、官员避责瘫痪、商业银行抢跑抽贷、受助企业补贴倾销以及“国家账本被受助旧巨头俘获从而扼杀颠覆性创新”的慢性僵死陷阱。
