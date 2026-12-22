import os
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

def load_module(module_name, file_path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod

ui = load_module("ui_components", "scripts/ui_components.py")
data_mod = load_module("generate_wfm_data", "data/generate_wfm_data.py")
opt_mod = load_module("shift_optimizer", "01_scheduling_and_skilling/shift_optimizer.py")
rta_mod = load_module("adherence_alerts", "02_rta_intraday_monitoring/adherence_alerts_automation.py")
cfg_mod = load_module("config_validation", "04_medicaid_routing_configs/config_validation_check.py")

pdf_mod = load_module("build_pdf_report", "scripts/build_pdf_report.py") if os.path.exists("scripts/build_pdf_report.py") else None
email_mod = load_module("send_email_report", "scripts/send_email_report.py") if os.path.exists("scripts/send_email_report.py") else None

st.set_page_config(page_title="WFM & RTA Command Center (24/7)", page_icon="🏥", layout="wide")
ui.inject_wfm_dark_css()

@st.cache_data
def get_datasets(seed, date_tag):
    return data_mod.build_wfm_datasets(seed=seed, save_to_disk=False)

with st.sidebar:
    st.header("🏥 WFM Control Desk")
    op_mode = st.radio("Operational Mode", ["🔴 Live Intraday RTA Desk", "📅 Offline WFM Planning"])
    st.divider()
    global_sla_goal = st.slider("Service Level Goal (%)", 70, 95, 80)
    adherence_goal = st.slider("Schedule Adherence Goal (%)", 85, 98, 92)
    late_cutoff = st.number_input("Late Login Cutoff (Mins)", 1, 15, 5)
    st.divider()
    is_us_holiday = st.toggle("🇺🇸 US Federal Holiday (-70% Vol)", False)
    is_india_holiday = st.toggle("🇮🇳 Indian Holiday (+15% Leave)", False)
    st.divider()
    uploaded_csv = st.file_uploader("Upload Custom Interval CSV", type=["csv"])
    sim_seed = st.number_input("Synthetic Seed", 1, 999, 42)
    if st.button("Regenerate Data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    # ==========================================================================
    # SHIFT HANDOVER REPORT (SELECT DATE & SHIFT 1 / 2 / 3 FOR PDF & EMAIL)
    # ==========================================================================
    st.divider()
    with st.expander("📄 Shift Handover Report (PDF & Email)", expanded=False):
        now_est_sb = datetime.now(ZoneInfo("America/New_York"))
        today_sb = now_est_sb.strftime("%Y-%m-%d")
        df_int_sb, _, df_skill_sb, _, _, _ = get_datasets(sim_seed, today_sb)
        if uploaded_csv is not None:
            uploaded_csv.seek(0)
            df_int_sb = pd.read_csv(uploaded_csv)
            uploaded_csv.seek(0)

        all_rep_dates = sorted(df_int_sb["date"].unique())
        report_date = st.selectbox(
            "📅 Report Date",
            all_rep_dates,
            index=all_rep_dates.index(today_sb) if today_sb in all_rep_dates else 0,
            key="sb_rep_date",
        )
        shift_choice = st.selectbox(
            "🕒 Shift Scope",
            [
                "All Shifts (Full 24-Hour Day)",
                "Shift 1: Morning (06:00-14:30 EST | 16:30-01:00 IST)",
                "Shift 2: Afternoon (14:00-22:30 EST | 00:30-09:00 IST)",
                "Shift 3: Night (22:00-06:30 EST | 08:30-17:00 IST)",
            ],
            key="sb_rep_shift",
        )

        spike_sb = st.session_state.get("live_spike_pct", 15)
        absences_sb = st.session_state.get("live_absences", 3)
        bo_pool_sb = st.session_state.get("live_bo_pool", 12)
        defer_sb = st.session_state.get("live_defer_coaching", True)

        rep_day_data = df_int_sb[df_int_sb["date"] == report_date].copy()
        if "record_type" in rep_day_data.columns and (rep_day_data["record_type"] == "Advance_Forecast").all():
            rep_day_data["actual_call_volume"] = rep_day_data["forecast_call_volume"]

        if is_us_holiday:
            rep_day_data[["forecast_call_volume", "actual_call_volume"]] = (
                (rep_day_data[["forecast_call_volume", "actual_call_volume"]] * 0.30).round().astype(int).clip(lower=1)
            )

        rep_live_df = rta_mod.optimize_live_rta_response(
            rep_day_data, spike_sb, absences_sb - (3 if defer_sb else 0), bo_pool_sb, global_sla_goal / 100.0
        )
        est_hr_sb = now_est_sb.hour + (now_est_sb.minute / 60.0)
        rep_roster = rta_mod.get_live_3shift_roster(df_skill_sb, report_date, est_hr_sb, is_us_holiday, is_india_holiday)
        filt_roster, filt_live = rta_mod.filter_report_by_shift(rep_roster, rep_live_df, shift_choice)
        team_df = rta_mod.summarize_shift_by_team(filt_roster)

        shift_tag = shift_choice.split(":")[0].replace(" ", "_") if not shift_choice.startswith("All") else "24Hr_All_Shifts"
        shift_calls = int(filt_live["Live_Call_Vol"].sum())
        shift_ot = filt_live["Voluntary_OT_Triggered"].sum() * 0.5
        shift_working = len(filt_roster[~filt_roster["Shift_Status"].str.contains("Off|Holiday")])
        shift_off = len(filt_roster[filt_roster["Shift_Status"].str.contains("Off|Holiday")])
        net_working = max(0, shift_working - absences_sb)
        queue_name = rep_day_data["queue_name"].iloc[0] if "queue_name" in rep_day_data.columns else "Medicaid_Member_Services_24x7"

        team_lines = (
            " | ".join(f"{r['team']}: {r['Working_Active']} Working ({r['Weekly_Off_Holiday']} Off)" for _, r in team_df.iterrows())
            if not team_df.empty else "All Teams"
        )

        handover_text = (
            f"24/7 WFM & RTA SHIFT HANDOVER ({report_date} | {shift_choice})\n"
            f"Queue Handled: {queue_name} | Total Shift Calls: {shift_calls:,} calls (Surge: {spike_sb:+d}%)\n"
            f"Shift Headcount: {shift_working} Scheduled ({net_working} Net Working after {absences_sb} Absences) | {shift_off} Weekly Off/Holiday\n"
            f"Team Breakdown: {team_lines}\n"
            f"SLA Goal: {global_sla_goal}% | Shift OT Required: {shift_ot:.1f} hrs (${shift_ot * 36:,.0f} Est. Cost)"
        )

        st.caption(f"**Calls:** {shift_calls:,} • **Net Staff:** {net_working} • **OT:** {shift_ot:.1f} hrs")
        if not team_df.empty:
            st.dataframe(team_df, use_container_width=True, hide_index=True)

        recipient_input = st.text_input(
            "📧 Recipient Email(s)",
            placeholder="Blank = st.secrets default",
            key="sb_rep_email",
        )

        if pdf_mod:
            pdf_bytes = pdf_mod.generate_letterhead_pdf(
                f"{report_date} ({shift_choice.split(' (')[0]})", handover_text, filt_roster, filt_live
            )
            st.download_button(
                "📥 Download Letterhead PDF",
                data=pdf_bytes,
                file_name=f"WFM_Report_{report_date}_{shift_tag}.pdf",
                mime="application/pdf",
                use_container_width=True,
                key="sb_dl_pdf",
            )
            if email_mod and st.button("📧 Email PDF Report", use_container_width=True, key="sb_send_email"):
                ok, status_msg = email_mod.send_handover_email(
                    f"{report_date} - {shift_choice.split(' (')[0]}",
                    handover_text,
                    pdf_bytes,
                    recipient_email=recipient_input,
                    filename=f"WFM_Report_{report_date}_{shift_tag}.pdf",
                )
                if ok:
                    st.success(f"✅ {status_msg}")
                else:
                    st.error(f"❌ {status_msg}")

st.title("🏥 Healthcare WFM & Real-Time Analyst (RTA) Command Center")
if op_mode == "📅 Offline WFM Planning":
    now_est = datetime.now(ZoneInfo("America/New_York"))
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    st.info(f"🕒 **US (EST):** {now_est.strftime('%a, %b %d, %Y | %I:%M %p')} • **India (IST):** {now_ist.strftime('%I:%M %p')} • **Mode:** {op_mode}")

    df_int, df_log, df_skill, df_rta, df_route, df_hours = get_datasets(sim_seed, now_est.strftime("%Y-%m-%d"))
    if uploaded_csv is not None:
        uploaded_csv.seek(0)
        df_int = pd.read_csv(uploaded_csv)

    t_opt, t_var, t_cfg = st.tabs(["📅 24/7 3-Shift MILP Optimizer", "📊 Forecast vs. Actual", "⚙️ Routing Audit"])

    with t_opt:
        c1, c2, c3, c4 = st.columns(4)
        vol_30m = c1.number_input("30-Min Call Volume", 10, 2000, 180, step=10)
        aht_sec = c2.number_input("AHT (sec)", 60, 1800, 410, step=10)
        sla_target = c3.slider("Interval SLA Target (%)", 60, 95, global_sla_goal) / 100.0
        shrinkage = c4.slider("Planned Shrinkage (%)", 10, 45, 28) / 100.0

        agents = opt_mod.erlang_c_required(vol_30m, aht_sec, sla_target)
        m1, m2, m3 = st.columns(3)
        m1.metric("Traffic Intensity", f"{(vol_30m * aht_sec) / 1800.0:.2f} Erlangs")
        m2.metric("In-Seat Agents", f"{agents} Agents")
        m3.metric("Rostered Headcount", f"{math.ceil(agents / (1.0 - shrinkage))} Agents")

        st.divider()
        all_dates_off = sorted(df_int["date"].unique())
        today_str = now_est.strftime("%Y-%m-%d")
        default_off_idx = all_dates_off.index(today_str) if today_str in all_dates_off else len(all_dates_off) - 1
        opt_day = st.selectbox("Select Date for 24/7 3-Shift Roster (Includes 1-Month Advance)", all_dates_off, index=default_off_idx)

        roster_plan, cov_df = opt_mod.optimize_intraday_shifts(
            df_int[df_int["date"] == opt_day], sla_target=global_sla_goal / 100.0,
            shrinkage=shrinkage, is_us_holiday=is_us_holiday, is_india_holiday=is_india_holiday
        )

        col_l, col_r = st.columns([1.2, 1.8])
        with col_l:
            st.dataframe(roster_plan, use_container_width=True, hide_index=True)
            mc1, mc2 = st.columns(2)
            mc1.metric("Active (3 Shifts)", f"{roster_plan.iloc[:3]['Working_Agents'].sum()} Agents")
            mc2.metric("Total Roster (+WO)", f"{roster_plan['Working_Agents'].sum()} Agents")
            st.download_button("⬇️ Download 3-Shift CSV", roster_plan.to_csv(index=False).encode("utf-8"), f"roster_{opt_day}.csv", "text/csv")
        with col_r:
            fig_opt = go.Figure()
            fig_opt.add_trace(go.Bar(x=cov_df["Interval_EST"], y=cov_df["Required_Agents"], name="Required", marker_color="#95A5A6"))
            fig_opt.add_trace(go.Scatter(x=cov_df["Interval_EST"], y=cov_df["Optimized_Staff_Supply"], name="3-Shift Supply", line=dict(color="#2ECC71", width=3)))
            fig_opt.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.6)", height=340)
            st.plotly_chart(fig_opt, use_container_width=True)

        st.dataframe(df_skill, use_container_width=True)

    with t_var:
        hist_df = df_int[df_int["record_type"] != "Advance_Forecast"] if "record_type" in df_int.columns else df_int
        daily_summary = hist_df.groupby(["date", "day_of_week"], as_index=False).agg(
            {"forecast_call_volume": "sum", "actual_call_volume": "sum", "service_level_pct": "mean"}
        )
        daily_summary["APE_%"] = ((daily_summary["actual_call_volume"] - daily_summary["forecast_call_volume"]).abs() / daily_summary["actual_call_volume"] * 100).round(1)
        st.metric("Overall Monthly MAPE", f"{daily_summary['APE_%'].mean():.2f}%", "Target: < 8.0%")
        st.plotly_chart(px.line(daily_summary, x="date", y=["forecast_call_volume", "actual_call_volume"], markers=True, template="plotly_dark"), use_container_width=True)

    with t_cfg:
        st.dataframe(df_route, use_container_width=True)
        st.dataframe(df_hours, use_container_width=True)
        errors = cfg_mod.validate_medicaid_dataframes(df_route, df_hours)
        if errors:
            st.error(f"❌ Audit Failed: {errors}")
        else:
            st.success("✅ Config Audit Passed: 0 errors.")
else:
    @st.fragment(run_every=10)
    def render_live_rta_desk():
        now_est = datetime.now(ZoneInfo("America/New_York"))
        now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
        live_tick = int(now_est.timestamp()) // 10
        st.info(f"🟢 **LIVE 24/7:** US (EST): **{now_est.strftime('%I:%M:%S %p')}** • India (IST): **{now_ist.strftime('%I:%M:%S %p')}**")

        df_int, df_log, df_skill, df_rta, _, _ = get_datasets(sim_seed, now_est.strftime("%Y-%m-%d"))
        if uploaded_csv is not None:
            uploaded_csv.seek(0)
            df_int = pd.read_csv(uploaded_csv)

        live_dates = sorted(df_int[df_int["record_type"] != "Advance_Forecast"]["date"].unique()) if "record_type" in df_int.columns else sorted(df_int["date"].unique())
        interval_options = df_int["interval_est"].unique().tolist()
        elapsed_slots = [t for t in interval_options if t <= now_est.strftime("%H:%M")]
        default_slot = elapsed_slots[-1] if elapsed_slots else interval_options[0]

        c_d1, c_d2 = st.columns([1, 2])
        selected_date = c_d1.selectbox("Operating Date", live_dates, index=len(live_dates) - 1)
        live_slot = c_d2.select_slider("🕒 Live Progress Marker (EST)", options=interval_options, value=default_slot)

        day_data = df_int[df_int["date"] == selected_date].copy()
        if is_us_holiday:
            day_data[["forecast_call_volume", "actual_call_volume"]] = (day_data[["forecast_call_volume", "actual_call_volume"]] * 0.30).round().astype(int).clip(lower=1)

        day_data["Feed_Status"] = day_data["interval_est"].apply(lambda t: "🟢 LIVE" if t == live_slot else ("✅ DONE" if t < live_slot else "⚪ UPCOMING"))
        rng_live = np.random.default_rng(live_tick)
        progress_ratio = min(1.0, max(0.05, (((now_est.minute % 30) * 60) + now_est.second) / 1800.0))
        mask = day_data["interval_est"] == live_slot
        day_data.loc[mask, "actual_call_volume"] = (day_data.loc[mask, "actual_call_volume"] * progress_ratio).round().astype(int).clip(lower=1)

        s1, s2, s3, s4 = st.columns(4)
        spike_pct = s1.slider("🚨 Live Call Surge (%)", -10, 50, 15, step=5, key="live_spike_pct")
        absences = s2.slider("🤒 Unplanned Absences", 0, 15, 3, key="live_absences")
        bo_pool = s3.slider("🔄 Cross-Trained Claims", 0, 20, 12, key="live_bo_pool")
        defer_coaching = s4.toggle("⏸️ Defer Coaching (+3 FTEs)", True, key="live_defer_coaching")

        base_df = rta_mod.optimize_live_rta_response(day_data, spike_pct, absences, bo_pool, global_sla_goal / 100.0)
        live_df = rta_mod.optimize_live_rta_response(day_data, spike_pct, absences - (3 if defer_coaching else 0), bo_pool, global_sla_goal / 100.0)
        live_df.insert(1, "Feed_Status", day_data["Feed_Status"].values)

        elapsed_df = live_df[live_df["Interval_EST"] <= live_slot]
        active_row = live_df[live_df["Interval_EST"] == live_slot].iloc[0]
        live_sla = round(min(98.5, max(61.0, 83.5 - (spike_pct * 0.45) + float(rng_live.uniform(-2.2, 2.2)))), 1)
        final_ot = live_df["Voluntary_OT_Triggered"].sum() * 0.5
        saved_ot = (base_df["Voluntary_OT_Triggered"].sum() * 0.5 - final_ot) * 36.0

        # 1. TOP: LIVE TELEMETRY KPIs & PROGRESSIVE GRAPH
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric(f"Calls ({live_slot})", f"{int(active_row['Live_Call_Vol'])}", f"{int(rng_live.integers(0, 8))} waiting")
        k2.metric("Real-Time SLA", f"{live_sla}%", f"{live_sla - global_sla_goal:+.1f}% vs Goal")
        k3.metric("Claims Reskilled", f"{elapsed_df['Reskill_Claims_to_Voice'].max()} / {bo_pool}")
        k4.metric("OT Hours Needed", f"{final_ot:.1f} hrs", f"${final_ot * 36:,.0f} Cost", delta_color="inverse")
        k5.metric("OT Saved", f"${saved_ot:,.0f}")

        fig_live = go.Figure()
        for col, name, color in [
            ("Available_Voice_Staff", "Voice Staff", "#E74C3C"),
            ("Reskill_Claims_to_Voice", "Reskilled Claims", "#F1C40F"),
            ("Voluntary_OT_Triggered", "Voluntary OT", "#3498DB")
        ]:
            fig_live.add_trace(go.Bar(x=elapsed_df["Interval_EST"], y=elapsed_df[col], name=name, marker_color=color))
        fig_live.add_trace(go.Scatter(x=elapsed_df["Interval_EST"], y=elapsed_df["ErlangC_Required"], name="Live Demand", line=dict(color="#2ECC71", width=3)))
        fig_live.update_layout(barmode="stack", template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(15,23,42,0.6)", hovermode="x unified")
        st.plotly_chart(fig_live, use_container_width=True)

        # 2. MIDDLE: LIVE INTERVAL MITIGATION ACTION PLAN
        st.subheader("📋 Interval-by-Interval Live Mitigation Action Plan")
        on_tgt = int((live_df["Live_RTA_Action"] == "On Target (No Action)").sum())
        tot_row = pd.DataFrame([{
            "Interval_EST": f"TOTAL ({len(live_df)} Slots)",
            "Feed_Status": "24-Hr Sum",
            "Live_Call_Vol": int(live_df["Live_Call_Vol"].sum()),
            "Available_Voice_Staff": int(live_df["Available_Voice_Staff"].sum()),
            "ErlangC_Required": int(live_df["ErlangC_Required"].sum()),
            "Reskill_Claims_to_Voice": int(live_df["Reskill_Claims_to_Voice"].sum()),
            "Voluntary_OT_Triggered": int(live_df["Voluntary_OT_Triggered"].sum()),
            "Post_Opt_Staff": int(live_df["Post_Opt_Staff"].sum()),
            "Live_RTA_Action": f"{len(live_df) - on_tgt} Mitigated | {on_tgt} On Target"
        }])
        st.dataframe(pd.concat([live_df, tot_row], ignore_index=True), use_container_width=True, hide_index=True)

        # 3. BOTTOM: 3-SHIFT ROSTER BREAKDOWN & HISTORICAL LOGS
        st.divider()
        st.subheader("👥 24/7 3-Shift Roster, Team & Per-Shift Call Summary")
        est_hour = int(live_slot.split(":")[0]) + (int(live_slot.split(":")[1]) / 60.0)
        roster_3s = rta_mod.get_live_3shift_roster(df_skill, selected_date, est_hour, is_us_holiday, is_india_holiday)
        act_df = roster_3s[roster_3s["Shift_Status"].str.contains("Working Now")]
        oth_df = roster_3s[roster_3s["Shift_Status"].str.contains("Other Shift")]
        off_df = roster_3s[roster_3s["Shift_Status"].str.contains("Off|Holiday")]

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("🟢 Working Now (Active Shift)", f"{max(0, len(act_df) - absences)} Agents", f"{len(act_df)} Sched - {absences} Absent")
        r2.metric("🟡 Other 2 Shifts Today", f"{len(oth_df)} Agents")
        r3.metric("⚪ Weekly Off / Holiday", f"{len(off_df)} Agents")
        r4.metric("🏢 Total 3-Shift Pool", f"{len(roster_3s)} Employees")

        sum_col1, sum_col2 = st.columns([1.4, 1])
        with sum_col1:
            st.markdown("**📞 Call Volume & OT by Shift**")
            st.dataframe(rta_mod.summarize_calls_by_shift(live_df, day_data), use_container_width=True, hide_index=True)
        with sum_col2:
            st.markdown("**🏢 Headcount by Delivery Team**")
            st.dataframe(rta_mod.summarize_shift_by_team(roster_3s), use_container_width=True, hide_index=True)

        with st.expander("📋 View Who Is Working in Each Shift & Who Is Off", expanded=False):
            v_cnt = int((roster_3s["primary_skill"] == "Voice_Member_Eligibility").sum())
            c_cnt = len(roster_3s) - v_cnt
            st.caption(
                f"**Whole Roster Count:** {len(roster_3s)} Employees ({v_cnt} Voice | {c_cnt} Claims) • "
                f"**Working Now:** {len(act_df)} • **Other 2 Shifts:** {len(oth_df)} • **Weekly Off / Holiday:** {len(off_df)}"
            )
            tab1, tab2, tab3 = st.tabs([
                f"🟢 Active ({len(act_df)})",
                f"🟡 Other 2 Shifts ({len(oth_df)})",
                f"⚪ Off/Holiday ({len(off_df)})"
            ])
            tab1.dataframe(act_df, use_container_width=True, hide_index=True)
            tab2.dataframe(oth_df, use_container_width=True, hide_index=True)
            tab3.dataframe(off_df, use_container_width=True, hide_index=True)

        late_df = rta_mod.filter_adherence_alerts(df_log, late_cutoff, adherence_goal)
        c_l, c_r = st.columns(2)
        c_l.dataframe(df_rta, use_container_width=True)
        c_r.dataframe(late_df, use_container_width=True)

    render_live_rta_desk()

ui.render_footer()
