import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

def build_wfm_datasets(seed=42, save_to_disk=False):
    np.random.seed(seed)

    # 1. Skilling Matrix (30 Agents across Voice Inbound & Back-Office Claims)
    agents = []
    teams = ["Team_Alpha_EST", "Team_Bravo_EST", "Team_Charlie_EST"]
    for i in range(1, 31):
        agent_id = f"AGT_{100 + i}"
        primary_skill = "Voice_Member_Eligibility" if i <= 18 else "Claims_BackOffice"
        secondary_skill = "Claims_BackOffice" if i <= 12 else ("Voice_Provider_Support" if i <= 24 else "None")
        agents.append({
            "agent_id": agent_id,
            "agent_name": f"Agent_{i:02d}",
            "team": teams[i % 3],
            "shift_start_est": "08:00" if i % 2 == 0 else "09:30",
            "shift_end_est": "17:00" if i % 2 == 0 else "18:30",
            "primary_skill": primary_skill,
            "primary_proficiency": int(np.random.choice([4, 5], p=[0.3, 0.7])),
            "secondary_skill": secondary_skill,
            "secondary_proficiency": 3 if secondary_skill != "None" else 0,
            "cross_trained_flag": "Yes" if secondary_skill != "None" else "No"
        })
    df_skilling = pd.DataFrame(agents)

    # 2. Anchor dynamically to US EST date so TODAY is always the active live operating day
    today_dt = datetime.now(ZoneInfo("America/New_York")).replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0)
    if today_dt.weekday() == 5:
        today_dt -= timedelta(days=1)
    elif today_dt.weekday() == 6:
        today_dt -= timedelta(days=2)

    start_date = today_dt - timedelta(days=27)
    spike_day_str = (today_dt - timedelta(days=7)).strftime("%Y-%m-%d")
    shrinkage_day_str = (today_dt - timedelta(days=2)).strftime("%Y-%m-%d")
    monday_surge_str = (today_dt - timedelta(days=4)).strftime("%Y-%m-%d")

    intervals = []
    intraday_weights = [
        0.03, 0.04, 0.06, 0.07, 0.08, 0.08, 0.07, 0.06, 0.05, 0.04,
        0.05, 0.06, 0.07, 0.07, 0.06, 0.05, 0.03, 0.02, 0.01, 0.00
    ]

    for day_offset in range(28):
        current_day = start_date + timedelta(days=day_offset)
        if current_day.weekday() >= 5:
            continue

        day_str = current_day.strftime("%Y-%m-%d")
        day_multiplier = 1.20 if current_day.weekday() == 0 else (0.90 if current_day.weekday() == 4 else 1.0)
        event_multiplier = 1.18 if day_str == spike_day_str else 1.0

        for idx, weight in enumerate(intraday_weights):
            interval_time = (datetime.combine(current_day, datetime.min.time()) + timedelta(hours=8, minutes=30 * idx)).strftime("%H:%M")
            base_calls = 450 * day_multiplier * weight * 10
            forecast_calls = max(5, int(round(base_calls)))
            actual_calls = max(4, int(round(forecast_calls * event_multiplier * np.random.normal(1.0, 0.06))))

            forecast_claims = max(3, int(round(forecast_calls * 0.45)))
            actual_claims = max(2, int(round(forecast_claims * np.random.normal(1.0, 0.05))))

            forecast_aht_sec = 410
            actual_aht_sec = int(round(forecast_aht_sec * (1.08 if event_multiplier > 1 else np.random.normal(1.0, 0.04))))

            scheduled_agents = max(4, int(np.ceil((forecast_calls * forecast_aht_sec) / 1800 / 0.82)))
            shrinkage_shock = -3 if day_str == shrinkage_day_str else 0
            staffed_agents = max(3, scheduled_agents + int(np.random.choice([-1, 0, 0, 1])) + shrinkage_shock)

            ratio = staffed_agents / max(1, scheduled_agents)
            service_level = min(99.5, max(52.0, round(82.0 * ratio * (1 / event_multiplier) + np.random.normal(0, 2.5), 1)))

            intervals.append({
                "date": day_str,
                "day_of_week": current_day.strftime("%A"),
                "interval_est": interval_time,
                "queue_name": "Medicaid_Member_Services",
                "forecast_call_volume": forecast_calls,
                "actual_call_volume": actual_calls,
                "forecast_claim_volume": forecast_claims,
                "actual_claim_volume": actual_claims,
                "forecast_aht_sec": forecast_aht_sec,
                "actual_aht_sec": actual_aht_sec,
                "scheduled_agents": scheduled_agents,
                "actual_staffed_agents": staffed_agents,
                "service_level_pct": service_level
            })
    df_intervals = pd.DataFrame(intervals)

    # 3. Agent Login Logs (Includes TODAY and past 4 days for Live Adherence Monitoring)
    login_logs = []
    for _, agent in df_skilling.iterrows():
        for day_offset in range(23, 28):
            log_dt = start_date + timedelta(days=day_offset)
            if log_dt.weekday() >= 5:
                continue
            log_date = log_dt.strftime("%Y-%m-%d")
            sched_start = datetime.strptime(f"{log_date} {agent['shift_start_est']}", "%Y-%m-%d %H:%M")
            delay_mins = int(np.random.choice([0, 0, 1, 2, 8, 14], p=[0.4, 0.3, 0.1, 0.1, 0.06, 0.04]))
            actual_login = sched_start + timedelta(minutes=delay_mins)
            adherence_pct = round(max(82.0, 100.0 - (delay_mins / 480.0 * 100) - np.random.uniform(0, 2.5)), 1)

            login_logs.append({
                "date": log_date,
                "agent_id": agent["agent_id"],
                "scheduled_start_est": agent["shift_start_est"],
                "actual_login_est": actual_login.strftime("%H:%M"),
                "late_minutes": delay_mins,
                "scheduled_minutes": 480,
                "in_adherence_minutes": int(round(480 * (adherence_pct / 100))),
                "schedule_adherence_pct": adherence_pct
            })
    df_logins = pd.DataFrame(login_logs)

    # 4. RTA Spike Mitigation Log (Dynamically dated to match recent anomalies)
    df_rta = pd.DataFrame([
        {
            "date": spike_day_str,
            "time_est": "10:30",
            "trigger_event": "Call volume +18% above forecast; SLA dipped to 68.4%",
            "action_taken": "Reskilled 6 cross-trained Claims agents to Voice_Member_Services for 2 hours",
            "impact_result": "SLA recovered to 81.2% by 11:30 EST"
        },
        {
            "date": monday_surge_str,
            "time_est": "09:00",
            "trigger_event": "Monday morning backlog + 2 unplanned absences",
            "action_taken": "Deferred non-urgent team huddles from 10:00 EST to 15:30 EST",
            "impact_result": "Preserved 84.5% morning Service Level"
        },
        {
            "date": shrinkage_day_str,
            "time_est": "13:00",
            "trigger_event": "Unplanned shrinkage hit 34% (3 late/absent agents)",
            "action_taken": "Offered 2 hours voluntary OT to early-shift agents; paused back-office audit queue",
            "impact_result": "Closed day at 79.8% cumulative SLA"
        }
    ])

    # 5. Medicaid Routing Configs
    df_route = pd.DataFrame([
        {"reason_code": "MCD_ELIG_01", "category": "Member Eligibility & Renewal", "target_queue_id": "Q_VOICE_ELIG_EN", "sla_target_sec": 20, "sla_pct_goal": 80, "priority_tier": 1},
        {"reason_code": "MCD_CLM_02", "category": "Provider Claim Status Inquiry", "target_queue_id": "Q_VOICE_PROV_CLM", "sla_target_sec": 30, "sla_pct_goal": 80, "priority_tier": 2},
        {"reason_code": "MCD_PA_03", "category": "Urgent Prior Authorization", "target_queue_id": "Q_VOICE_CLINICAL_PA", "sla_target_sec": 15, "sla_pct_goal": 85, "priority_tier": 1},
        {"reason_code": "MCD_ADJ_04", "category": "Back-Office Claim Adjustment", "target_queue_id": "Q_BO_CLAIMS_ADJ", "sla_target_sec": 86400, "sla_pct_goal": 95, "priority_tier": 3},
        {"reason_code": "MCD_RX_05", "category": "Pharmacy Benefit Helpdesk", "target_queue_id": "Q_VOICE_PHARM_SUP", "sla_target_sec": 20, "sla_pct_goal": 80, "priority_tier": 1}
    ])

    df_hours = pd.DataFrame([
        {"state_program": "State_Medicaid_East", "queue_group": "Voice_Inbound", "open_time_est": "08:00", "close_time_est": "18:00", "days_active": "Mon-Fri", "holiday_override": "Closed_Federal_Holidays"},
        {"state_program": "State_Medicaid_East", "queue_group": "Claims_BackOffice", "open_time_est": "07:00", "close_time_est": "19:00", "days_active": "Mon-Sat", "holiday_override": "Skeleton_Crew"}
    ])

    if save_to_disk:
        for folder in ["01_scheduling_and_skilling", "02_rta_intraday_monitoring", "04_medicaid_routing_configs", "data"]:
            os.makedirs(folder, exist_ok=True)
        df_skilling.to_csv("01_scheduling_and_skilling/skilling_matrix.csv", index=False)
        df_intervals.to_csv("data/raw_interval_calls_claims.csv", index=False)
        df_logins.to_csv("data/simulated_agent_login_logs.csv", index=False)
        df_rta.to_csv("02_rta_intraday_monitoring/rta_spike_mitigation_log.csv", index=False)
        df_route.to_csv("04_medicaid_routing_configs/medicaid_skill_routing_table.csv", index=False)
        df_hours.to_csv("04_medicaid_routing_configs/interval_operating_hours.csv", index=False)

    return df_intervals, df_logins, df_skilling, df_rta, df_route, df_hours

if __name__ == "__main__":
    build_wfm_datasets(save_to_disk=True)
