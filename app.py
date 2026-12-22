import sys
import math
import importlib.util
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# Helper to cleanly import modules from numbered enterprise folders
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

@st.cache_data
def get_datasets(seed):
    return data_mod.build_wfm_datasets(seed=seed, save_to_disk=False)

# ==============================================================================
# SIDEBAR CONTROLS
# ==============================================================================
with st.sidebar:
    st.header("🏥 WFM Control Desk")
    st.markdown("**Client:** US Medicaid Operations  \n**Shift Window:** 08:00 – 18:00 EST")
    st.divider()

    st.subheader("🎛️ Global SLA & Thresholds")
    global_sla_goal = st.slider("Service Level Goal (%)", 70, 95, 80)
    adherence_goal = st.slider("Schedule Adherence Goal (%)", 85, 98, 92)
    late_cutoff = st.number_input("Late Login Cutoff (Mins)", min_value=1, max_value=15, value=5)

    st.divider()
    st.subheader("🔄 Simulation Controls")
    sim_seed = st.number_input("Dataset Seed", min_value=1, max_value=999, value=42)
    if st.button("Regenerate Synthetic Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.divider()
    st.caption("Modular Enterprise Architecture | 100% Synthetic Data")

df_int, df_log, df_skill, df_rta, df_route, df_hours = get_datasets(sim_seed)

# ==============================================================================
# MAIN DASHBOARD TABS
# ==============================================================================
st.title("🏥 Healthcare WFM & Real-Time Analyst (RTA) Command Center")
st.caption("Modular Workforce Management Suite: MILP Shift Optimization, Intraday RTA, Variance Review & Medicaid Config Audit")

tab1, tab2, tab3, tab4 = st.tabs([
    "📅 1. Shift Optimizer & Skilling",
    "⚡ 2. RTA Live Queue & Adherence",
    "📊 3. Forecast vs. Actual Review",
    "⚙️ 4. Medicaid Routing Configs"
])

# ==============================================================================
# TAB 1: ERLANG C + MILP SHIFT & LUNCH OPTIMIZER + SKILLING MATRIX
# ==============================================================================
with tab1:
    st.subheader("1A. Single-Interval Erlang C Staffing Calculator")
    col1, col2, col3, col4 = st.columns(4)
    vol_30m = col1.number_input("30-Min Call Volume", min_value=10, max_value=2000, value=180, step=10)
    aht_sec = col2.number_input("Average Handle Time (sec)", min_value=60, max_value=1800, value=410, step=10)
    sla_target = col3.slider("Interval SLA Target (% in 20s)", 60, 95, global_sla_goal) / 100.0
    shrinkage = col4.slider("Total Planned Shrinkage (%)", 10, 45, 28) / 100.0

    traffic_intensity = (vol_30m * aht_sec) / 1800.0
    agents = math.ceil(traffic_intensity) + 1
    while True:
        u, c, erlang_b_inv = traffic_intensity, agents, 1.0
        for i in range(1, c + 1):
            erlang_b_inv = 1.0 + (i / u) * erlang_b_inv
        pw = 1.0 / (1.0 + (1.0 - (u / c)) * (c / u) * (erlang_b_inv - 1.0))
        sl = 1.0 - pw * math.exp(-(c - u) * (20 / aht_sec))
        if sl >= sla_target or agents > 500:
            break
        agents += 1

    req_scheduled = math.ceil(agents / (1.0 - shrinkage))
    m1, m2, m3 = st.columns(3)
    m1.metric("Traffic Intensity (Erlangs)", f"{traffic_intensity:.2f}")
    m2.metric("Base In-Seat Agents Needed", f"{agents} Agents", f"Est. SLA: {sl*100:.1f}%")
    m3.metric("Total Rostered Headcount (Incl. Shrinkage)", f"{req_scheduled} Agents")

    st.divider()
    st.subheader("1B. Automated Shift & Staggered Lunch Optimizer (MILP Solver)")
    st.caption("Solves for the minimum agents across 5 US EST shift patterns (with staggered 30-min lunches) to meet every 30-min interval demand.")

    opt_day = st.selectbox("Select Date to Optimize Full-Day Shift Roster", sorted(df_int["date"].unique()), key="opt_date")
    roster_plan, cov_df = opt_mod.optimize_intraday_shifts(
        df_int[df_int["date"] == opt_day],
        sla_target=global_sla_goal / 100.0,
        shrinkage=shrinkage
    )

    c1, c2 = st.columns([1, 2])
    with c1:
        st.markdown("**Optimal Shift Allocation**")
        st.dataframe(roster_plan, use_container_width=True)
        st.metric("Minimum Total Roster Needed", f"{roster_plan['Optimal_Agents_Assigned'].sum()} Agents")
        st.download_button(
            label="⬇️ Download Optimized Shift Plan (CSV)",
            data=roster_plan.to_csv(index=False).encode("utf-8"),
            file_name=f"optimized_shift_plan_{opt_day}.csv",
            mime="text/csv"
        )
    with c2:
        st.markdown("**Optimized Staff Supply vs. Erlang C Demand Curve (After Staggered Lunches)**")
        fig_opt = go.Figure()
        fig_opt.add_trace(go.Bar(
            x=cov_df["Interval_EST"],
            y=cov_df["Required_Agents"],
            name="Required In-Seat Agents",
            marker_color="#95A5A6"
        ))
        fig_opt.add_trace(go.Scatter(
            x=cov_df["Interval_EST"],
            y=cov_df["Optimized_Staff_Supply"],
            name="Optimized Shift Supply",
            line=dict(color="#2ECC71", width=3),
            mode="lines+markers"
        ))
        fig_opt.update_layout(
            xaxis_title="Interval (US EST)",
            yaxis_title="Agent Headcount",
            hovermode="x unified",
            height=340
        )
        st.plotly_chart(fig_opt, use_container_width=True)

    st.divider()
    st.subheader("1C. Agent Cross-Skilling Matrix (Voice Inbound vs. Back-Office Claims)")
    skill_filter = st.selectbox("Filter by Primary Skill", ["All"] + list(df_skill["primary_skill"].unique()))
    filtered_skill = df_skill if skill_filter == "All" else df_skill[df_skill["primary_skill"] == skill_filter]
    st.dataframe(filtered_skill, use_container_width=True)

# ==============================================================================
# TAB 2: RTA LIVE QUEUE, RESKILLING RECOMMENDER & ADHERENCE
# ==============================================================================
with tab2:
    st.subheader("Intraday Interval Monitor (US EST Business Hours)")
    selected_date = st.selectbox("Select Operating Date (2026-11-10 = +18% Spike)", sorted(df_int["date"].unique()))
    day_data = df_int[df_int["date"] == selected_date]

    # Live RTA Reskilling Optimizer Alert for the worst-performing interval
    worst_row = day_data.loc[day_data["service_level_pct"].idxmin()]
    req_now, pull_agents = opt_mod.calculate_rta_reskill_recommendation(
        worst_row["actual_call_volume"],
        worst_row["actual_aht_sec"],
        worst_row["actual_staffed_agents"],
        global_sla_goal / 100.0
    )
    if pull_agents > 0:
        st.warning(
            f"⚡ **Live RTA Optimization Alert ({worst_row['interval_est']} EST):** Service Level dipped to "
            f"**{worst_row['service_level_pct']}%**. Recommended Action: Immediately reskill **{pull_agents} cross-trained "
            f"back-office Claims agents** to Voice queues (Need {req_now} in-seat, currently {int(worst_row['actual_staffed_agents'])} staffed)."
        )
    else:
        st.success(f"✅ **Intraday Queue Healthy:** All 30-minute intervals on {selected_date} meet staffing thresholds.")

    k1, k2, k3, k4 = st.columns(4)
    fc_sum, ac_sum = day_data["forecast_call_volume"].sum(), day_data["actual_call_volume"].sum()
    k1.metric("Total Forecast Calls", int(fc_sum))
    k2.metric("Total Actual Calls", int(ac_sum), f"{((ac_sum - fc_sum) / fc_sum) * 100:+.1f}% vs Forecast")
    k3.metric("Avg Service Level", f"{day_data['service_level_pct'].mean():.1f}%", f"Goal: {global_sla_goal}%")
    k4.metric("Avg Staffed vs. Scheduled", f"{day_data['actual_staffed_agents'].mean():.1f} / {day_data['scheduled_agents'].mean():.1f}")

    fig_sla = go.Figure()
    fig_sla.add_trace(go.Bar(x=day_data["interval_est"], y=day_data["actual_call_volume"], name="Actual Calls", marker_color="#4A90E2"))
    fig_sla.add_trace(go.Scatter(x=day_data["interval_est"], y=day_data["service_level_pct"], name="Service Level %", yaxis="y2", line=dict(color="#E74C3C", width=3)))
    fig_sla.add_hline(y=global_sla_goal, line_dash="dash", line_color="green", yref="y2", annotation_text=f"{global_sla_goal}% SLA Goal")
    fig_sla.update_layout(
        title=f"Intraday Call Volume vs. Service Level ({selected_date})",
        yaxis=dict(title="Call Volume"),
        yaxis2=dict(title="Service Level (%)", overlaying="y", side="right", range=[40, 105]),
        hovermode="x unified"
    )
    st.plotly_chart(fig_sla, use_container_width=True)

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("**🚨 Real-Time Analyst (RTA) Spike Mitigation Log**")
        st.dataframe(df_rta, use_container_width=True)
    with c_right:
        st.markdown("**⏱️ Schedule Adherence Alerts (via `adherence_alerts_automation.py`)**")
        late_df = rta_mod.filter_adherence_alerts(df_log, late_cutoff, adherence_goal)
        st.dataframe(late_df, use_container_width=True)

# ==============================================================================
# TAB 3: FORECAST VS ACTUAL
# ==============================================================================
with tab3:
    st.subheader("Daily Forecast vs. Actual Call & Claim Variance")
    daily_summary = df_int.groupby(["date", "day_of_week"], as_index=False).agg({
        "forecast_call_volume": "sum",
        "actual_call_volume": "sum",
        "forecast_claim_volume": "sum",
        "actual_claim_volume": "sum",
        "service_level_pct": "mean"
    })
    daily_summary["Call_Variance_%"] = (
        (daily_summary["actual_call_volume"] - daily_summary["forecast_call_volume"])
        / daily_summary["forecast_call_volume"] * 100
    ).round(1)
    daily_summary["APE_%"] = (
        (daily_summary["actual_call_volume"] - daily_summary["forecast_call_volume"]).abs()
        / daily_summary["actual_call_volume"] * 100
    ).round(1)
    daily_summary["service_level_pct"] = daily_summary["service_level_pct"].round(1)

    st.metric("Overall Monthly Forecast MAPE", f"{daily_summary['APE_%'].mean():.2f}%", "Target: < 8.0%")
    fig_var = px.line(
        daily_summary,
        x="date",
        y=["forecast_call_volume", "actual_call_volume"],
        markers=True,
        title="Daily Forecast vs. Actual Inbound Calls"
    )
    st.plotly_chart(fig_var, use_container_width=True)
    st.dataframe(daily_summary, use_container_width=True)

# ==============================================================================
# TAB 4: MEDICAID ROUTING CONFIGS
# ==============================================================================
with tab4:
    st.subheader("Medicaid Skill Routing & Operating Hours Reference Tables")
    st.dataframe(df_route, use_container_width=True)
    st.dataframe(df_hours, use_container_width=True)

    validation_errors = cfg_mod.validate_medicaid_dataframes(df_route, df_hours)
    if validation_errors:
        st.error(f"❌ Config Audit Failed: {validation_errors}")
    else:
        st.success("✅ Live Audit via `config_validation_check.py`: 0 duplicate codes | 0 unmapped queues | All SLA targets valid.")
