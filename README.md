# 🏥 Healthcare WFM & Real-Time Analyst (RTA) Command Center

An enterprise-grade, dual-mode Workforce Management (WFM) and Real-Time Analyst (RTA) operations platform ([Live Streamlit App](https://streamlit.app)) engineered for US Medicaid customer service and claims operations across dual timezones (**US EST** & **India IST**).

## About

Healthcare WFM & RTA Command Center provides a modular, zero-PHI operations suite that bridges pre-shift mathematical capacity planning with real-time intraday queue mitigation.

Built and maintained by [@SRINIVASTA](https://github.com/SRINIVASTA), this repository integrates an **Erlang C** staffing engine, a **Mixed-Integer Linear Programming (MILP)** shift & staggered lunch optimizer, a **10-second live market-style intraday RTA telemetry desk**, automated schedule adherence auditing, and pre-deployment Medicaid skill-routing validation.

> **🔴 Live Interactive Command Center:** [Launch Streamlit App](https://streamlit.app)

---

## Modules in this Repo

| Module | Description |
| :--- | :--- |
| `01_scheduling_and_skilling/shift_optimizer.py` | Offline capacity planning engine combining **Erlang C** staffing math with a **SciPy MILP solver** to optimize headcount across 5 staggered US EST shifts and 30-minute lunch breaks. |
| `02_rta_intraday_monitoring/adherence_alerts_automation.py` | Real-time intraday re-optimizer and adherence auditor. Computes zero-cost back-office Claims-to-Voice reskilling, voluntary Overtime triggers, and late-login exceptions (`>5 mins` or `<92%` adherence). |
| `04_medicaid_routing_configs/config_validation_check.py` | Pre-deployment configuration governance script that validates Medicaid reason-code routing tables, SLA priority bounds, and queue operating hours for duplicate or unmapped rules. |
| `data/generate_wfm_data.py` | Dynamic US EST calendar-anchored synthetic data engine generating rolling 4-week 30-minute call/claim intervals, cross-skilling matrices, login timestamps, and RTA mitigation logs (100% HIPAA-safe, zero PHI/PII). |
| `ui_components.py` | Decoupled presentation styling module delivering a responsive dark-mode UI, metric card polish, Streamlit toolbar cleanup, and a fixed author branding bar. |
| `app.py` | Unified dual-mode Streamlit gateway switching between **🔴 Live Intraday RTA Desk** (`@st.fragment(run_every=10)` live telemetry) and **📅 Offline WFM Planning**. |

---

### Architecture & Workflow

```mermaid
flowchart TD
    subgraph Data_Engine_Layer["Synthetic Telemetry & Calendar Layer (US EST Anchored)"]
        A["data/generate_wfm_data.py<br>Dynamic 4-Week Rolling Generator"] e1@-->|"30-Min Call/Claim Curves"| B["In-Memory WFM Datasets<br>100% Synthetic / Zero PHI"]
        A e2@-->|"Agent Rosters & Login Logs"| B
    end

    subgraph Presentation_Gateway["Streamlit Dual-Mode Gateway (app.py + ui_components.py)"]
        B e3@-->|"Select Operational Mode"| C{"WFM Mode Router"}
    end

    subgraph Offline_Planning_Mode["Mode 1: Offline WFM Planning (Pre-Shift)"]
        C e4@-->|"Forecast Demand + Shrinkage"| D["shift_optimizer.py<br>Erlang C + SciPy MILP Solver"]
        D e5@-->|"Staggered Shifts & Lunches"| E["Optimal Roster & Supply Curve<br>CSV Schedule Export"]
        C e6@-->|"Forecast vs. Actuals"| F["Variance & MAPE Scorecard<br>Daily Call & Claim Review"]
        C e7@-->|"Routing & Hours Tables"| G["config_validation_check.py<br>Medicaid Routing Audit"]
    end

    subgraph Live_RTA_Mode["Mode 2: Live Intraday RTA Desk (10s Auto-Ticking)"]
        C e8@-->|"Real-Time US EST / IST Clocks"| H["adherence_alerts_automation.py<br>Live Spike & Absence Re-Optimizer"]
        H e9@-->|"Cost-Control Toggle"| I["Defer Coaching & Huddles<br>+3 In-Seat FTEs at $0 Cost"]
        I e10@-->|"Priority 1: Back-Office Pool"| J["Reskill Claims -> Voice<br>Then Trigger Voluntary OT"]
        J e11@-->|"End-of-Shift Reporting"| K["One-Click US Ops Handover<br>OT Spend & Savings Brief"]
    end

    e1@{ animate: true }
    e2@{ animate: true }
    e3@{ animate: true }
    e4@{ animate: true }
    e5@{ animate: true }
    e6@{ animate: true }
    e7@{ animate: true }
    e8@{ animate: true }
    e9@{ animate: true }
    e10@{ animate: true }
    e11@{ animate: true }
```

---

### Key Capabilities

* **Dual-Mode Operational Workflow:** Seamlessly toggle between **Offline WFM Planning** (pre-shift MILP roster generation, custom CSV forecast uploads, MAPE review, and routing config audits) and **Live Intraday RTA Desk** (real-time queue surge & absenteeism mitigation).
* **10-Second Live Market-Style Telemetry (`@st.fragment(run_every=10)`):** Synchronizes live **US Eastern Time (EST)** and **India Standard Time (IST)** shift clocks, tracks monotonic cumulative call arrivals inside the active 30-minute interval, and auto-advances the `LIVE NOW` progress marker across the intraday chart.
* **Cost-Conscious Intraday Optimization:** Prioritizes zero-cost operational levers first—deferring non-essential coaching/huddles (`+3` recovered FTEs) and reskilling cross-trained back-office Claims specialists to Voice queues before authorizing paid Voluntary Overtime (`$36/hr` blended rate), with live OT budget savings tracked automatically.
* **One-Click US Operations Shift Handover:** Generates a structured end-of-shift executive brief summarizing volume variance, peak concurrency, reskilling moves, overtime spend, and schedule adherence exceptions.

---

## Repository Structure

```text
healthcare-wfm-rta-portfolio/
│
├── 01_scheduling_and_skilling/
│   └── shift_optimizer.py                     # Erlang C + SciPy MILP shift & staggered lunch solver
├── 02_rta_intraday_monitoring/
│   └── adherence_alerts_automation.py         # Live intraday reskilling/OT solver & adherence auditor
├── 04_medicaid_routing_configs/
│   └── config_validation_check.py             # Pre-deployment Medicaid routing & SLA config validator
├── data/
│   └── generate_wfm_data.py                   # Dynamic US EST date-anchored synthetic data engine
├── scripts/
│   ├── build_02_rta_excel.py                  # Optional Excel intraday tracker generator (.xlsx)
│   └── build_03_reporting_files.py            # Optional Excel variance & PowerPoint deck builder
├── app.py                                     # Main dual-mode Streamlit WFM & RTA Command Center
├── ui_components.py                           # Dark-mode CSS theme & fixed author branding footer
├── requirements.txt                           # Python dependencies
├── LICENSE                                    # MIT License
└── README.md
```

---

## Installation & Quick Start

You can launch the live cloud deployment immediately or run the dashboard locally:

### 1. Clone the Repository

```bash
git clone https://github.com
cd healthcare-wfm-rta-portfolio
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Launch the Application

```bash
streamlit run app.py
```

Open your browser and navigate to `http://localhost:8501`.

---

## License

This repository is licensed under the MIT License — Copyright (c) 2026 [SRINIVASTA](https://github.com/SRINIVASTA).

## Disclaimer

All call volumes, handle times, agent IDs, login timestamps, and Medicaid routing codes in this repository are **100% synthetic** and algorithmically generated for operational demonstration purposes. No real patient, provider, or proprietary corporate data (PHI/PII) is used.

---

* **Lead Architect & Developer:** [T A Srinivas (Srinivasta)](https://github.com/SRINIVASTA)

### 🌐 Let’s Connect

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/srinivas-t-a-557637119/)
[![Kaggle](https://img.shields.io/badge/Kaggle-20BEFF?style=for-the-badge&logo=kaggle&logoColor=white)](https://www.kaggle.com/srinivasta)
[![Email](https://img.shields.io/badge/Email-D14836?style=for-the-badge&logo=gmail&logoColor=white)](mailto:tasrinivass@gmail.com)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/SRINIVASTA)
[![Website](https://img.shields.io/badge/Website-000000?style=for-the-badge&logo=website&logoColor=white)](https://srinivasta.github.io)

💡 *“Bridging two decades of operational and financial wisdom with modern data engineering to deliver real-world, measurable workforce solutions.”*
