# 🏥 Healthcare WFM & Real-Time Analyst (RTA) Command Center (24/7)

An enterprise-grade, dual-mode **24/7 Workforce Management (WFM)** and **Real-Time Analyst (RTA)** operations platform engineered for US Medicaid customer service and claims operations across dual timezones (**US EST** & **India IST**).

## About

Healthcare WFM & RTA Command Center provides a modular, zero-PHI operations suite that bridges **24/7 3-shift pre-shift capacity planning** (including 1-month advance forecasting, weekly off-rotations, and dual US/India holiday adjustments) with **real-time intraday queue mitigation** and **automated letterhead PDF & email reporting**.

Built and maintained by [@SRINIVASTA](https://github.com/SRINIVASTA), this repository integrates an **Erlang C** staffing engine, a **24/7 3-Shift Mixed-Integer Linear Programming (MILP)** optimizer with midnight wrap-around support, a **10-second live intraday RTA telemetry desk**, automated schedule adherence auditing, pre-deployment Medicaid skill-routing validation, and a decoupled **ReportLab PDF & Gmail SMTP** handover pipeline.

<img src="assets/desktop.png" alt="Healthcare WFM & Real-Time Analyst (RTA) Command Center Dashboard">

---

## Modules in this Repo

| Module | Description |
| :--- | :--- |
| `01_scheduling_and_skilling/shift_optimizer.py` | 24/7 offline capacity planning engine combining **Erlang C** staffing math with a **SciPy MILP solver** across **3 core shifts** (Morning, Afternoon, Night) with midnight wrap-around support, staggered 30-min lunch waves, **5-on/2-off weekly off rotation (`1.4x`)**, and US/India holiday multipliers. |
| `02_rta_intraday_monitoring/adherence_alerts_automation.py` | Real-time intraday re-optimizer, 3-shift live roster classifier (`Working Now`, `Other 2 Shifts`, `Weekly Off / Holiday`), per-shift & per-team aggregator, and adherence auditor (excluding off-duty/holiday staff). |
| `04_medicaid_routing_configs/config_validation_check.py` | Pre-deployment configuration governance script validating 24/7 Medicaid reason-code routing tables, SLA priority bounds, and queue operating hours for duplicate or unmapped rules. |
| `data/generate_wfm_data.py` | Dynamic US EST calendar-anchored synthetic data engine generating a **rolling 59-day window** (27 past days + Today + **31 days advance forecast**) across **48 half-hour intervals (`00:00–23:30`)** and **60 employees** across 3 delivery teams (100% HIPAA-safe, zero PHI/PII). |
| `scripts/ui_components.py` | Decoupled presentation styling module delivering a responsive dark-mode UI, metric card polish, Streamlit toolbar cleanup, and a fixed author branding bar. |
| `scripts/letterhead_config.py` | Standalone **ReportLab** letterhead engine reading branding, logo/QR auto-cropping, contact vector icons, watermark, and footer details securely from `st.secrets`. |
| `scripts/build_pdf_report.py` | Multi-page Letter-sized PDF generator compiling executive handover briefs, 3-shift employee rosters, and 48-interval mitigation tables with bold summary total rows. |
| `scripts/send_email_report.py` | Standalone Gmail SMTP multi-part pipeline dispatching generated letterhead PDF reports to stakeholders via `st.secrets`. |
| `app.py` | Thin, unified dual-mode Streamlit gateway switching between **🔴 Live Intraday RTA Desk** (`@st.fragment(run_every=10)` live telemetry) and **📅 Offline WFM Planning**, with a sidebar **Shift Handover PDF & Email** generator. |

---

### Architecture & Workflow

```mermaid
flowchart TD
    subgraph Data_Engine_Layer["24/7 Synthetic Telemetry & 59-Day Calendar Layer (US EST Anchored)"]
        A["data/generate_wfm_data.py<br>27 Past + Today + 31 Advance Days"] e1@-->|"48-Interval 24/7 Curves"| B["In-Memory WFM Datasets<br>100% Synthetic / Zero PHI"]
        A e2@-->|"60-Agent 3-Shift Rosters"| B
    end

    subgraph Presentation_Gateway["Streamlit Dual-Mode Gateway (app.py + scripts/ui_components.py)"]
        B e3@-->|"Select Operational Mode"| C{"WFM Mode Router"}
    end

    subgraph Offline_Planning_Mode["Mode 1: Offline WFM Planning (1-Month Advance)"]
        C e4@-->|"Forecast + Holiday Flags"| D["shift_optimizer.py<br>Erlang C + 3-Shift MILP Solver"]
        D e5@-->|"Morning / Afternoon / Night + WO"| E["24/7 Roster & Supply Curve<br>CSV Schedule Export"]
        C e6@-->|"Historical Actuals"| F["Variance & MAPE Scorecard<br>Daily Call & Claim Review"]
        C e7@-->|"24/7 Routing & Hours"| G["config_validation_check.py<br>Medicaid Routing Audit"]
    end

    subgraph Live_RTA_Mode["Mode 2: Live Intraday RTA Desk (10s Auto-Ticking)"]
        C e8@-->|"Real-Time US EST / IST Clocks"| H["adherence_alerts_automation.py<br>Live Spike & 3-Shift Roster Engine"]
        H e9@-->|"Cost-Control Toggle"| I["Defer Coaching & Huddles<br>+3 In-Seat FTEs at \$0 Cost"]
        I e10@-->|"Priority 1: Back-Office Pool"| J["Reskill Claims -> Voice<br>Then Trigger Voluntary OT"]
    end

    subgraph Reporting_Pipeline["Sidebar Handover & Delivery Layer (st.secrets Driven)"]
        J e11@-->|"Select Date & Shift 1 / 2 / 3"| K["scripts/letterhead_config.py<br>ReportLab Header, QR & Footer"]
        K e12@-->|"Branding & Watermark"| L["scripts/build_pdf_report.py<br>Multi-Page PDF + Summary Totals"]
        L e13@-->|"PDF Bytes Payload"| M["scripts/send_email_report.py<br>Gmail SMTP Stakeholder Delivery"]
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
    e12@{ animate: true }
    e13@{ animate: true }
```

---

### Key Capabilities

* **24/7 3-Shift Follow-the-Sun Operations:** Models **Shift 1: Morning** (`06:00–14:30 EST` / `16:30–01:00 IST`), **Shift 2: Afternoon** (`14:00–22:30 EST` / `00:30–09:00 IST`), and **Shift 3: Night** (`22:00–06:30 EST` / `08:30–17:00 IST`) across 48 half-hour intervals with 5-on/2-off weekly rotation cohorts (`Team_Alpha_US`, `Team_Bravo_IND`, `Team_Charlie_24x7`).
* **1-Month Advance Roster Planning & Holiday Toggles:** Generates a rolling 59-day horizon (27 historical days, live today, and 31 advance forecast days) with one-click toggles for **US Federal Holidays** (`-70%` call volume) and **Indian Public Holidays** (`+15%` leave buffer).
* **10-Second Live Intraday Telemetry (`@st.fragment(run_every=10)`):** Synchronizes live **US Eastern Time (EST)** and **India Standard Time (IST)** clocks, tracks cumulative call arrivals inside the active 30-minute interval, and displays live active headcount, per-shift call totals, and team breakdowns.
* **Cost-Conscious Intraday Optimization:** Prioritizes zero-cost operational levers first—deferring non-essential coaching/huddles (`+3` recovered FTEs) and reskilling cross-trained back-office Claims specialists to Voice queues before authorizing paid Voluntary Overtime (`$36/hr` blended rate).
* **White-Labeled ReportLab PDF & Automated Email Delivery:** Select any date (past, live today, or 1-month advance) and scope (**All 24 Hours** or **Shift 1 / 2 / 3**) from the sidebar to generate a multi-page custom letterhead PDF with summary totals and email it directly to stakeholders.

---

## Repository Structure

```text
healthcare-wfm-rta-portfolio/
│
├── .streamlit/
│   └── secrets.toml                           # Letterhead branding & Gmail SMTP credentials (gitignored)
├── 01_scheduling_and_skilling/
│   └── shift_optimizer.py                     # 24/7 3-Shift Erlang C + SciPy MILP solver
├── 02_rta_intraday_monitoring/
│   └── adherence_alerts_automation.py         # Live RTA re-optimizer, 3-shift roster & adherence auditor
├── 04_medicaid_routing_configs/
│   └── config_validation_check.py             # Pre-deployment Medicaid routing & SLA config validator
├── assets/
│   ├── desktop.png                            # Dashboard preview screenshot
│   ├── logo.png                               # Optional letterhead logo
│   └── qr.png                                 # Optional letterhead QR code
├── data/
│   └── generate_wfm_data.py                   # Rolling 59-day (24/7) US EST date-anchored data engine
├── scripts/
│   ├── ui_components.py                       # Dark-mode CSS theme & fixed author branding footer
│   ├── letterhead_config.py                   # ReportLab letterhead, vector icons, watermark & footer
│   ├── build_pdf_report.py                    # Multi-page PDF report builder with summary totals
│   ├── send_email_report.py                   # Gmail SMTP multi-part PDF attachment dispatcher
│   ├── build_02_rta_excel.py                  # Optional Excel intraday tracker generator (.xlsx)
│   └── build_03_reporting_files.py            # Optional Excel variance & PowerPoint deck builder
├── app.py                                     # Thin dual-mode Streamlit WFM & RTA Command Center
├── requirements.txt                           # Python dependencies (streamlit, scipy, plotly, reportlab, etc.)
├── LICENSE                                    # MIT License
└── README.md
```

---

## Installation & Quick Start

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
