import math
import pandas as pd

def _erlang_c_live(vol_30m, aht_sec, sla_target=0.80, target_sec=20):
    """Calculates live in-seat agents required to hit target SLA."""
    if vol_30m <= 0:
        return 1
    u = (vol_30m * aht_sec) / 1800.0
    agents = math.ceil(u) + 1
    while agents < 300:
        c = agents
        erlang_b_inv = 1.0
        for i in range(1, c + 1):
            erlang_b_inv = 1.0 + (i / u) * erlang_b_inv
        pw = 1.0 / (1.0 + (1.0 - (u / c)) * (c / u) * (erlang_b_inv - 1.0))
        sl = 1.0 - pw * math.exp(-(c - u) * (target_sec / aht_sec))
        if sl >= sla_target:
            return agents
        agents += 1
    return agents

def filter_adherence_alerts(df_log, late_threshold_mins=5, min_adherence_pct=92.0):
    """Flags active agents breaching late login thresholds or schedule adherence SLAs (excludes WO/Holiday)."""
    active_log = df_log.copy()
    if "shift_status" in active_log.columns:
        active_log = active_log[~active_log["shift_status"].str.contains("Off|Holiday", na=False)]

    alerts = active_log[
        (active_log["late_minutes"] > late_threshold_mins) |
        (active_log["schedule_adherence_pct"] < min_adherence_pct)
    ].copy()

    alerts["alert_reason"] = alerts.apply(
        lambda r: "Late Login & Low Adherence"
        if (r["late_minutes"] > late_threshold_mins and r["schedule_adherence_pct"] < min_adherence_pct)
        else ("Late Login" if r["late_minutes"] > late_threshold_mins else "Low Adherence"),
        axis=1
    )
    return alerts.sort_values(by=["date", "late_minutes"], ascending=[True, False])

def optimize_live_rta_response(day_df, spike_pct=0, absent_agents=0, cross_trained_pool=12, sla_target=0.80):
    """
    Live Intraday Re-Optimizer: Solves interval-by-interval for the optimal mix of:
    1) Zero-cost cross-trained Claims agents reskilled to Voice (capped at pool)
    2) Voluntary Overtime (OT) hours triggered only when the back-office pool is exhausted
    """
    results = []
    for _, row in day_df.iterrows():
        sim_calls = int(round(row["actual_call_volume"] * (1 + spike_pct / 100.0)))
        sim_aht = int(round(row["actual_aht_sec"] * (1 + (spike_pct * 0.25) / 100.0)))
        base_staff = max(1, int(row["actual_staffed_agents"]) - absent_agents)

        req_agents = _erlang_c_live(sim_calls, sim_aht, sla_target)
        deficit = max(0, req_agents - base_staff)

        reskilled_from_bo = min(deficit, cross_trained_pool)
        ot_agents_needed = deficit - reskilled_from_bo
        final_staff = base_staff + reskilled_from_bo + ot_agents_needed

        action = "On Target (No Action)"
        if reskilled_from_bo > 0 and ot_agents_needed == 0:
            action = f"Pull {reskilled_from_bo} Claims -> Voice"
        elif ot_agents_needed > 0:
            action = f"Pull {reskilled_from_bo} Claims + {ot_agents_needed} OT"

        results.append({
            "Interval_EST": row["interval_est"],
            "Live_Call_Vol": sim_calls,
            "Available_Voice_Staff": base_staff,
            "ErlangC_Required": req_agents,
            "Reskill_Claims_to_Voice": reskilled_from_bo,
            "Voluntary_OT_Triggered": ot_agents_needed,
            "Post_Opt_Staff": final_staff,
            "Live_RTA_Action": action
        })

    return pd.DataFrame(results)

def get_live_3shift_roster(
    df_skill: pd.DataFrame,
    selected_date: str,
    current_est_hour: float,
    is_us_holiday: bool = False,
    is_india_holiday: bool = False
) -> pd.DataFrame:
    """
    Enterprise 24/7 RTA Roster Engine: Maps every employee into Shift 1 (Morning),
    Shift 2 (Afternoon), Shift 3 (Night), Weekly Off (WO), or Holiday Leave (HL).
    """
    roster = df_skill.copy().reset_index(drop=True)
    day_num = pd.to_datetime(selected_date).dayofweek

    shift_labels, shift_states, est_windows, ist_windows = [], [], [], []

    for idx, _ in roster.iterrows():
        off_day_1 = idx % 7
        off_day_2 = (off_day_1 + 1) % 7

        mod_val = idx % 10
        if mod_val in (0, 1, 2, 3):
            s_name, est_w, ist_w = "Shift 1: Morning", "06:00 - 14:30 EST", "16:30 - 01:00 IST"
            is_working_now = (6.0 <= current_est_hour < 14.5)
        elif mod_val in (4, 5, 6, 7):
            s_name, est_w, ist_w = "Shift 2: Afternoon", "14:00 - 22:30 EST", "00:30 - 09:00 IST"
            is_working_now = (14.0 <= current_est_hour < 22.5)
        else:
            s_name, est_w, ist_w = "Shift 3: Night", "22:00 - 06:30 EST", "08:30 - 17:00 IST"
            is_working_now = (current_est_hour >= 22.0 or current_est_hour < 6.5)

        if day_num in (off_day_1, off_day_2):
            status = "⚪ Weekly Off (WO)"
        elif is_us_holiday and (idx % 3 != 0):
            status = "🏖️ US Holiday Off (HL)"
        elif is_india_holiday and (idx % 6 == 0):
            status = "🇮🇳 India Holiday Leave (HL)"
        elif is_working_now:
            status = "🟢 Working Now (Active Shift)"
        else:
            status = "🟡 Other Shift Today"

        shift_labels.append(s_name)
        shift_states.append(status)
        est_windows.append(est_w)
        ist_windows.append(ist_w)

    roster["Assigned_Shift"] = shift_labels
    roster["Shift_Status"] = shift_states
    roster["US_EST_Window"] = est_windows
    roster["India_IST_Window"] = ist_windows
    return roster

def summarize_calls_by_shift(live_df: pd.DataFrame, day_data: pd.DataFrame) -> pd.DataFrame:
    """Aggregates forecast calls, live actual calls, peak agents required, and OT hours across the 3 shifts."""
    df = live_df.copy()
    df["Forecast_Calls"] = day_data["forecast_call_volume"].values

    def map_shift(hhmm):
        hr = int(hhmm.split(":")[0]) + (int(hhmm.split(":")[1]) / 60.0)
        if 6.0 <= hr < 14.5:
            return "Shift 1: Morning (06:00-14:30 EST | 16:30-01:00 IST)"
        elif 14.5 <= hr < 22.0:
            return "Shift 2: Afternoon (14:30-22:00 EST | 01:00-08:30 IST)"
        else:
            return "Shift 3: Night (22:00-06:00 EST | 08:30-16:30 IST)"

    df["Shift"] = df["Interval_EST"].apply(map_shift)
    summary = df.groupby("Shift", as_index=False).agg(
        Forecast_Calls=("Forecast_Calls", "sum"),
        Live_Actual_Calls=("Live_Call_Vol", "sum"),
        Peak_Agents_Required=("ErlangC_Required", "max"),
        OT_Hours=("Voluntary_OT_Triggered", lambda x: round(x.sum() * 0.5, 1))
    )
    return summary
def filter_report_by_shift(
    roster_3s: pd.DataFrame,
    live_df: pd.DataFrame,
    shift_choice: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filters both the employee roster and 30-min interval plan strictly to the selected shift."""
    if shift_choice.startswith("All Shifts"):
        return roster_3s.copy(), live_df.copy()

    shift_key = shift_choice.split(" (")[0]
    filtered_roster = roster_3s[roster_3s["Assigned_Shift"] == shift_key].copy()

    def in_selected_shift(hhmm: str) -> bool:
        hr = int(hhmm.split(":")[0]) + (int(hhmm.split(":")[1]) / 60.0)
        if shift_key == "Shift 1: Morning":
            return 6.0 <= hr < 14.5
        elif shift_key == "Shift 2: Afternoon":
            return 14.0 <= hr < 22.5
        else:
            return hr >= 22.0 or hr < 6.5

    filtered_live = live_df[live_df["Interval_EST"].apply(in_selected_shift)].copy()
    return filtered_roster, filtered_live

def summarize_shift_by_team(filt_roster: pd.DataFrame) -> pd.DataFrame:
    """Summarizes active working staff vs. Weekly Off / Holiday staff per delivery team."""
    if "team" not in filt_roster.columns or filt_roster.empty:
        return pd.DataFrame()

    df = filt_roster.copy()
    df["Is_Off"] = df["Shift_Status"].str.contains("Off|Holiday", na=False)
    team_summary = df.groupby("team", as_index=False).agg(
        Total_Assigned=("agent_id", "count"),
        Working_Active=("Is_Off", lambda x: int((~x).sum())),
        Weekly_Off_Holiday=("Is_Off", lambda x: int(x.sum()))
    )
    return team_summary
