import sys
import math
import importlib.util
from datetime import datetime
from zoneinfo import ZoneInfo
import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import ui_components as ui

def load_module(module_name, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod

data_mod = load_module("generate_wfm_data", "data/generate_wfm_data.py")
opt_mod = load_module("shift_optimizer", "01_scheduling_and_skilling/shift_optimizer.py")
rta_mod = load_module("adherence_alerts", "02_rta_intraday_monitoring/adherence_alerts_automation.py")
cfg_mod = load_module("config_validation", "04_medicaid_routing_configs/config_validation_check.py")

st.set_page_config(
    page_title="Gainwell WFM & RTA Command Center",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)
ui.inject_wfm_dark_css()

@st.cache_data
def get_datasets(seed, current_date_str):
    return data_mod.build_wfm_datasets(seed=seed, save_to_disk=False)

# ==============================================================================
# SIDEBAR: OFFLINE VS. LIVE MODE SWITCHER & GLOBAL CONTROLS
# ==============================================================================
with st.sidebar:
    st.header("🏥 WFM Control Desk")
    op_mode = st.radio(
        "Select Operational Mode",
        ["🔴 Live Intraday RTA Desk", "📅 Offline WFM Planning"],
        help="Switch between Real-Time Queue Mitigation (Live Progressive Feed) and Pre-Shift Roster Optimization (Offline)"
    )
    st.divider()

    st.subheader("🎛️ Global SLA & Thresholds")
    global_sla_goal = st.slider("Service Level Goal (%)", 70, 95, 80)
    adherence_goal = st.slider("Schedule Adherence Goal (%)", 85, 98, 92)
    late_cutoff = st.number_input("Late Login Cutoff (Mins)", min_value=1, max_value=15, value=5)

    st.divider()
    st.subheader("📂 Data Source")
    uploaded_csv = st.file_uploader("Upload Custom Interval CSV (Optional)", type=["csv"])
    sim_seed = st.number_input("Synthetic Dataset Seed", min_value=1, max_value=999, value=42)
    if st.button("Regenerate Synthetic Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.caption("10s Live Telemetry Stream | 100% Synthetic Data")

st.title("🏥 Healthcare WFM & Real-Time Analyst (RTA) Command Center")

# ==============================================================================
# MODE 1: OFFLINE WFM PLANNING (PRE-SHIFT ROSTER, VARIANCE & CONFIGS)
# ==============================================================================
if op_mode == "📅 Offline WFM Planning":
    now_est = datetime.now(ZoneInfo("America/New_York"))
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    st.info(
        f"🕒 **Shift Clock:** US Operations (EST): **{now_est.strftime('%a, %b %d, %Y | %I:%M %p EST')}**  "
        f"•  India WFM Desk (IST): **{now_ist.strftime('%I:%M %p IST')}**  "
        f"•  Active Mode: **{op_mode}**"
    )

    df_int, df_log, df_skill, df_rta, df_route, df_hours = get_datasets(sim_seed, now_est.strftime("%Y-%m-%d"))
    if uploaded_csv is not None:
        df_int = pd.read_csv(uploaded_csv)

    t_opt, t_var, t_cfg = st.tabs([
        "📅 MILP Shift & Lunch Optimizer",
        "📊 Forecast vs. Actual & MAPE",
        "⚙️ Medicaid Routing Config Audit"
    ])

    with t_opt:
        st.subheader("1A. Single-Interval Erlang C Staffing Calculator")
        c1, c2, c3, c4 = st.columns(4)
        vol_30m = c1.number_input("30-Min Call Volume", min_value=10, max_value=2000, value=180, step=10)
        aht_sec = c2.number_input("Average Handle Time (sec)", min_value=60, max_value=1800, value=410, step=10)
        sla_target = c3.slider("Interval SLA Target (% in 20s)", 60, 95, global_sla_goal) / 100.0
        shrinkage = c4.slider("Total Planned Shrinkage (%)", 10, 45, 28) / 100.0

        traffic_intensity = (vol_30m * aht_sec) / 1800.0
        agents = opt_mod.erlang_c_required(vol_30m, aht_sec, sla_target)
        req_scheduled = math.ceil(agents / (1.0 - shrinkage))

        m1, m2, m3 = st.columns(3)
        m1.metric("Traffic Intensity (Erlangs)", f"{traffic_intensity:.2f}")
        m2.metric("Base In-Seat Agents Needed", f"{agents} Agents")
        m3.metric("Total Rostered Headcount (Incl. Shrinkage)", f"{req_scheduled} Agents")

        st.divider()
        st.subheader("1B. Pre-Shift MILP Roster & Staggered Lunch Optimizer")
        st.caption("Solves for minimum headcount across 5 US EST shifts with staggered 30-min lunches to cover every interval.")

        all_dates_off = sorted(df_int["date"].unique())
        opt_day = st.selectbox("Select Date to Build Shift Roster", all_dates_off, index=len(all_dates_off) - 1)
        roster_plan, cov_df = opt_mod.optimize_intraday_shifts(
            df_int[df_int["date"] == opt_day],
            sla_target=global_sla_goal / 100.0,
            shrinkage=shrinkage
        )

        col_l, col_r = st.columns([1, 2])
        with col_l:
            st.dataframe(roster_plan, use_container_width=True)
            st.metric("Minimum Total Roster Needed", f"{roster_plan['Optimal_Agents_Assigned'].sum()} Agents")
            st.download_button(
                "⬇️ Download Shift Schedule (CSV)",
                data=roster_plan.to_csv(index=False).encode("utf-8"),
                file_name=f"offline_shift_roster_{opt_day}.csv",
                mime="text/csv"
            )
        with col_r:
            fig_opt = go.Figure()
            fig_opt.add_trace(go.Bar(x=cov_df["Interval_EST"], y=cov_df["Required_Agents"], name="Required Agents", marker_color="#95A5A6"))
            fig_opt.add_trace(go.Scatter(x=cov_df["Interval_EST"], y=cov_df["Optimized_Staff_Supply"], name="Optimized Shift Supply", line=dict(color="#2ECC71", width=3)))
            fig_opt.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(15,23,42,0.6)",
                title="Optimized Shift Supply vs. Erlang C Demand",
                xaxis_title="Interval (EST)",
                yaxis_title="Headcount",
                hovermode="x unified",
                height=340
            )
            st.plotly_chart(fig_opt, use_container_width=True)

        st.divider()
        st.subheader("1C. Agent Cross-Skilling Matrix")
        skill_filter = st.selectbox("Filter by Primary Skill", ["All"] + list(df_skill["primary_skill"].unique()))
        filtered_skill = df_skill if skill_filter == "All" else df_skill[df_skill["primary_skill"] == skill_filter]
        st.dataframe(filtered_skill, use_container_width=True)

    with t_var:
        st.subheader("Daily Forecast vs. Actual Call & Claim Variance")
        daily_summary = df_int.groupby(["date", "day_of_week"], as_index=False).agg({
            "forecast_call_volume": "sum", "actual_call_volume": "sum",
            "forecast_claim_volume": "sum", "actual_claim_volume": "sum",
            "service_level_pct": "mean"
        })
        daily_summary["Call_Variance_%"] = ((daily_summary["actual_call_volume"] - daily_summary["forecast_call_volume"]) / daily_summary["forecast_call_volume"] * 100).round(1)
        daily_summary["APE_%"] = ((daily_summary["actual_call_volume"] - daily_summary["forecast_call_volume"]).abs() / daily_summary["actual_call_volume"] * 100).round(1)
        daily_summary["service_level_pct"] = daily_summary["service_level_pct"].round(1)

        st.metric("Overall Monthly Forecast MAPE", f"{daily_summary['APE_%'].mean():.2f}%", "Target: < 8.0%")
        fig_var = px.line(daily_summary, x="date", y=["forecast_call_volume", "actual_call_volume"], markers=True, title="Daily Forecast vs. Actual Inbound Calls")
        fig_var.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.6)")
        st.plotly_chart(fig_var, use_container_width=True)
        st.dataframe(daily_summary, use_container_width=True)

    with t_cfg:
        st.subheader("Medicaid Skill Routing & Operating Hours Reference Tables")
        st.dataframe(df_route, use_container_width=True)
        st.dataframe(df_hours, use_container_width=True)
        errors = cfg_mod.validate_medicaid_dataframes(df_route, df_hours)
        if errors:
            st.error(f"❌ Config Audit Failed: {errors}")
        else:
            st.success("✅ Live Audit via `config_validation_check.py`: 0 duplicate codes | 0 unmapped queues | All SLA targets valid.")
# ==============================================================================
# MODE 2: LIVE INTRADAY RTA DESK (10-SECOND PROGRESSIVE LIVE TELEMETRY)
# ==============================================================================
else:
    @st.fragment(run_every=10)
    def render_live_rta_desk():
        now_est = datetime.now(ZoneInfo("America/New_York"))
        now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
        live_tick = int(now_est.timestamp()) // 10

        st.info(
            f"🟢 **LIVE TELEMETRY STREAM (Ticks every 10s):** US Operations (EST): **{now_est.strftime('%a, %b %d, %Y | %I:%M:%S %p EST')}**  "
            f"•  India WFM Desk (IST): **{now_ist.strftime('%I:%M:%S %p IST')}**"
        )

        df_int, df_log, df_skill, df_rta, df_route, df_hours = get_datasets(sim_seed, now_est.strftime("%Y-%m-%d"))
        if uploaded_csv is not None:
            df_int = pd.read_csv(uploaded_csv)

        st.subheader(f"⚡ Live Intraday RTA Command Desk — Today ({now_est.strftime('%Y-%m-%d')})")

        all_dates = sorted(df_int["date"].unique())
        interval_options = df_int["interval_est"].unique().tolist()

        # Automatically snap slider to the real-world US EST 30-min interval
        current_hhmm = now_est.strftime("%H:%M")
        elapsed_slots = [t for t in interval_options if t <= current_hhmm]
        default_live_slot = elapsed_slots[-1] if elapsed_slots else interval_options[0]

        col_d1, col_d2 = st.columns([1, 2])
        selected_date = col_d1.selectbox(
            "Active Live Operating Date (Auto-Rolls Daily)",
            all_dates,
            index=len(all_dates) - 1
        )
        live_cutoff_interval = col_d2.select_slider(
            "🕒 Live Queue Progress Marker (Auto-Synced to US EST Clock)",
            options=interval_options,
            value=default_live_slot,
            help="Automatically advances across the shift every 30 minutes."
        )

        day_data = df_int[df_int["date"] == selected_date].copy()
        day_data["Feed_Status"] = day_data["interval_est"].apply(
            lambda t: "🟢 LIVE TICKING" if t == live_cutoff_interval else ("✅ COMPLETED" if t < live_cutoff_interval else "⚪ UPCOMING")
        )

        # Monotonic cumulative call arrivals inside the active 30-minute US EST interval
        rng_live = np.random.default_rng(live_tick)
        sec_into_interval = ((now_est.minute % 30) * 60) + now_est.second
        progress_ratio = min(1.0, max(0.05, sec_into_interval / 1800.0))

        active_mask = day_data["interval_est"] == live_cutoff_interval
        full_30m_target = day_data.loc[active_mask, "actual_call_volume"]
        day_data.loc[active_mask, "actual_call_volume"] = (
            (full_30m_target * progress_ratio).round().astype(int).clip(lower=1)
        )

        s1, s2, s3, s4 = st.columns([2, 2, 2, 2])
        live_spike_pct = s1.slider("🚨 Inject Live Call Surge (%)", -10, 50, 15, step=5)
        live_absences = s2.slider("🤒 Unplanned Agent Absences", 0, 15, 3)
        bo_pool_avail = s3.slider("🔄 Cross-Trained Claims Pool", 0, 20, 12)
        with s4:
            st.write("")
            defer_coaching = st.toggle(
                "⏸️ Defer Coaching & Huddles (+3 Agents)",
                value=True,
                help="Pulls 3 agents out of offline training/huddles back onto Voice phones at $0 extra cost before triggering paid Overtime."
            )

        baseline_opt_df = rta_mod.optimize_live_rta_response(
            day_data,
            spike_pct=live_spike_pct,
            absent_agents=live_absences,
            cross_trained_pool=bo_pool_avail,
            sla_target=global_sla_goal / 100.0
        )

        effective_absences = live_absences - (3 if defer_coaching else 0)
        live_opt_df = rta_mod.optimize_live_rta_response(
            day_data,
            spike_pct=live_spike_pct,
            absent_agents=effective_absences,
            cross_trained_pool=bo_pool_avail,
            sla_target=global_sla_goal / 100.0
        )
        live_opt_df.insert(1, "Feed_Status", day_data["Feed_Status"].values)

        # Slice live actuals ONLY up to LIVE NOW so the graph grows left-to-right in real time!
        elapsed_df = live_opt_df[live_opt_df["Interval_EST"] <= live_cutoff_interval].copy()

        active_row = live_opt_df[live_opt_df["Interval_EST"] == live_cutoff_interval].iloc[0]
        calls_waiting = int(rng_live.integers(1, 9)) if live_spike_pct >= 10 else int(rng_live.integers(0, 4))
        live_sla_now = round(min(98.5, max(61.0, 83.5 - (live_spike_pct * 0.45) + float(rng_live.uniform(-2.2, 2.2)))), 1)

        base_ot_hours = baseline_opt_df["Voluntary_OT_Triggered"].sum() * 0.5
        final_ot_hours = live_opt_df["Voluntary_OT_Triggered"].sum() * 0.5
        ot_cost_saved = (base_ot_hours - final_ot_hours) * 36.0
        final_ot_cost = final_ot_hours * 36.0

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric(f"Calls So Far ({live_cutoff_interval} EST)", f"{int(active_row['Live_Call_Vol'])} calls", f"{calls_waiting} callers in queue")
        k2.metric("Real-Time Queue SLA", f"{live_sla_now}%", f"{live_sla_now - global_sla_goal:+.1f}% vs {global_sla_goal}% Goal")
        k3.metric("Max Claims Reskilled", f"{elapsed_df['Reskill_Claims_to_Voice'].max()} / {bo_pool_avail} Pool")
        k4.metric("Total OT Hours Needed", f"{final_ot_hours:.1f} hrs", f"${final_ot_cost:,.0f} Est. Cost", delta_color="inverse")
        k5.metric("OT Budget Saved", f"${ot_cost_saved:,.0f}", "Via Coaching Deferral" if defer_coaching else "Toggle Off")

        fig_live = go.Figure()
        fig_live.add_trace(go.Bar(
            x=elapsed_df["Interval_EST"],
            y=elapsed_df["Available_Voice_Staff"],
            name="Base Voice Staff (Live)",
            marker_color="#E74C3C"
        ))
        fig_live.add_trace(go.Bar(
            x=elapsed_df["Interval_EST"],
            y=elapsed_df["Reskill_Claims_to_Voice"],
            name="Reskilled Claims Agents (Live)",
            marker_color="#F1C40F"
        ))
        fig_live.add_trace(go.Bar(
            x=elapsed_df["Interval_EST"],
            y=elapsed_df["Voluntary_OT_Triggered"],
            name="Voluntary OT Agents (Live)",
            marker_color="#3498DB"
        ))
        fig_live.add_trace(go.Scatter(
            x=elapsed_df["Interval_EST"],
            y=elapsed_df["ErlangC_Required"],
            name="Live Erlang C Demand (Actual)",
            line=dict(color="#2ECC71", width=3.5),
            mode="lines+markers"
        ))
        fig_live.add_trace(go.Scatter(
            x=day_data["interval_est"],
            y=day_data["scheduled_agents"],
            name="Planned Shift Baseline (Full Day)",
            line=dict(color="#64748b", width=1.5, dash="dot"),
            mode="lines"
        ))

        cutoff_idx = live_opt_df["Interval_EST"].tolist().index(live_cutoff_interval)
        fig_live.add_shape(
            type="line",
            x0=cutoff_idx, x1=cutoff_idx,
            y0=0, y1=1, yref="paper",
            line=dict(color="#38bdf8", width=2, dash="dash")
        )
        fig_live.add_annotation(
            x=cutoff_idx, y=1.06, yref="paper",
            text=f"LIVE NOW ({now_est.strftime('%I:%M:%S %p EST')})",
            showarrow=False,
            font=dict(color="#38bdf8", size=12)
        )

        fig_live.update_layout(
            barmode="stack",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(15,23,42,0.6)",
            title=f"Live Progressive Intraday Graph — {selected_date} (Elapsed up to {live_cutoff_interval} EST)",
            xaxis=dict(categoryorder="array", categoryarray=interval_options, title="Interval (US EST)"),
            yaxis=dict(title="Agent Headcount"),
            hovermode="x unified"
        )
        st.plotly_chart(fig_live, use_container_width=True)

        late_df = rta_mod.filter_adherence_alerts(df_log, late_cutoff, adherence_goal)
        today_late_count = len(late_df[late_df["date"] == selected_date])
        peak_row = live_opt_df.loc[live_opt_df["Live_Call_Vol"].idxmax()]

        with st.expander("📄 One-Click US Operations Shift Handover Report (Stakeholder Update)", expanded=False):
            handover_text = f"""US MEDICAID CONTACT CENTER — END-OF-SHIFT RTA HANDOVER SUMMARY
Date: {selected_date} | Generated: {now_est.strftime('%I:%M:%S %p EST')} ({now_ist.strftime('%I:%M:%S %p IST')})
---------------------------------------------------------------------------
1. VOLUME & SLA PERFORMANCE:
   - Forecasted Calls: {int(day_data['forecast_call_volume'].sum()):,} | Projected Live Volume: {int(live_opt_df['Live_Call_Vol'].sum()):,} ({live_spike_pct:+d}% variance)
   - Current Interval ({live_cutoff_interval} EST): {int(active_row['Live_Call_Vol'])} calls arrived so far | Real-Time SLA: {live_sla_now}% | Callers Waiting: {calls_waiting}
   - Peak Interval Load: {peak_row['Interval_EST']} EST ({int(peak_row['Live_Call_Vol'])} calls; {int(peak_row['ErlangC_Required'])} agents required)

2. REAL-TIME MITIGATION & COST CONTROL ACTIONS:
   - Coaching & Huddles Deferred: {'YES (+3 FTEs recovered at $0 cost)' if defer_coaching else 'NO'}
   - Back-Office Cross-Skilling: Up to {int(live_opt_df['Reskill_Claims_to_Voice'].max())} Claims agents reskilled to Voice queues during peak intervals
   - Voluntary Overtime Authorized: {final_ot_hours:.1f} total OT hours (${final_ot_cost:,.0f} est. spend | ${ot_cost_saved:,.0f} saved via coaching deferral)

3. SCHEDULE ADHERENCE & SHRINKAGE NOTES:
   - Unplanned Absences Logged: {live_absences} FTEs
   - Late Login / Adherence Exceptions Flagged Today: {today_late_count} agents (Threshold: >{late_cutoff} mins late or <{adherence_goal}% adherence)"""
            st.code(handover_text, language="text")
            st.download_button(
                "⬇️ Download Shift Handover Brief (.txt)",
                data=handover_text.encode("utf-8"),
                file_name=f"US_Ops_Shift_Handover_{selected_date}.txt",
                mime="text/plain"
            )

        st.markdown(f"**📋 Interval-by-Interval Live Optimization Action Plan ({selected_date})**")
        st.dataframe(live_opt_df, use_container_width=True)
        st.download_button(
            "⬇️ Export Live RTA Action Plan (CSV)",
            data=live_opt_df.to_csv(index=False).encode("utf-8"),
            file_name=f"live_rta_action_plan_{selected_date}.csv",
            mime="text/csv"
        )

        st.divider()
        c_left, c_right = st.columns(2)
        with c_left:
            st.markdown("**🚨 Recent RTA Spike Mitigation Log**")
            st.dataframe(df_rta, use_container_width=True)
        with c_right:
            st.markdown(f"**⏱️ Live Schedule Adherence Alerts (Including {selected_date})**")
            st.dataframe(late_df, use_container_width=True)

    render_live_rta_desk()

ui.render_footer()
