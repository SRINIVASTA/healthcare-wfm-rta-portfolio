# scripts/build_pdf_report.py
import io
import os
import sys
import importlib.util
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Load your standalone ReportLab letterhead_config.py
_lh_path = os.path.join(os.path.dirname(__file__), "letterhead_config.py")
_spec = importlib.util.spec_from_file_location("letterhead_config", _lh_path)
_lh_mod = importlib.util.module_from_spec(_spec)
sys.modules["letterhead_config"] = _lh_mod
_spec.loader.exec_module(_lh_mod)

get_letterhead_config = _lh_mod.get_letterhead_config
Page1LetterheadBlock = _lh_mod.Page1LetterheadBlock
draw_letterhead_footer = _lh_mod.draw_letterhead_footer
clean_pdf_text = _lh_mod.clean_pdf_text
REGULAR_FONT = _lh_mod.REGULAR_FONT
BOLD_FONT = _lh_mod.BOLD_FONT

EST_TZ = ZoneInfo("America/New_York")
IST_TZ = ZoneInfo("Asia/Kolkata")


def _build_styled_table(df: pd.DataFrame, col_widths: list[float], has_total_row: bool = False) -> Table:
    """Formats a pandas DataFrame into a ReportLab Table with an optional highlighted TOTAL row."""
    header_row = [clean_pdf_text(str(c).replace("_", " ").title()) for c in df.columns]
    data_rows = [
        [clean_pdf_text(val) for val in row]
        for row in df.itertuples(index=False, name=None)
    ]
    table_data = [header_row] + data_rows

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1A2B4C")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), BOLD_FONT),
        ("FONTSIZE", (0, 0), (-1, 0), 7.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
        ("TOPPADDING", (0, 0), (-1, 0), 5),
        ("FONTNAME", (0, 1), (-1, -1), REGULAR_FONT),
        ("FONTSIZE", (0, 1), (-1, -1), 7.0),
        ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#1E293B")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 1), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 3.5),
    ]

    if has_total_row and len(table_data) > 2:
        style_cmds.extend([
            ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, -1), (-1, -1), BOLD_FONT),
            ("TEXTCOLOR", (0, -1), (-1, -1), colors.HexColor("#0F172A")),
            ("LINEABOVE", (0, -1), (-1, -1), 1.0, colors.HexColor("#1A2B4C")),
        ])

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def generate_letterhead_pdf(
    selected_date: str,
    handover_text: str,
    roster_3s: pd.DataFrame,
    live_df: pd.DataFrame,
) -> bytes:
    """
    Generates a multi-page Letter-sized PDF report stamped with your st.secrets
    letterhead, footer, and optional watermark.
    """
    cfg = get_letterhead_config()
    watermark_txt = cfg.get("header_company", "")

    now_est_str = datetime.now(EST_TZ).strftime("%d-%b-%Y %I:%M %p EST")
    now_ist_str = datetime.now(IST_TZ).strftime("%d-%b-%Y %I:%M %p IST")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=portrait(letter),
        leftMargin=36,
        rightMargin=36,
        topMargin=24,
        bottomMargin=42,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName=BOLD_FONT,
        fontSize=12.5,
        textColor=colors.HexColor("#1A2B4C"),
        spaceBefore=6,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName=REGULAR_FONT,
        fontSize=8.0,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SectionBanner",
        parent=styles["Heading2"],
        fontName=BOLD_FONT,
        fontSize=9.5,
        textColor=colors.HexColor("#1A2B4C"),
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=(4, 6, 4, 6),
        spaceBefore=8,
        spaceAfter=6,
    )
    brief_style = ParagraphStyle(
        "BriefText",
        parent=styles["Normal"],
        fontName=REGULAR_FONT,
        fontSize=8.2,
        leading=12,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=8,
    )

    story = []

    # Page 1 Top Letterhead Block (from st.secrets)
    story.append(Page1LetterheadBlock(cfg=cfg, generated_at_ist=now_ist_str, width=540, height=68))
    story.append(Spacer(1, 6))

    # Report Title & Dual-Timezone Timestamp
    story.append(Paragraph(clean_pdf_text(f"24/7 WFM & RTA Shift Handover Report — Operating Date: {selected_date}"), title_style))
    story.append(Paragraph(clean_pdf_text(f"US Operations Clock: {now_est_str}  |  India WFM Desk Clock: {now_ist_str}"), subtitle_style))

    # Section 1: Executive Handover Brief
    story.append(Paragraph("1. EXECUTIVE SHIFT HANDOVER SUMMARY", section_style))
    formatted_brief = "<br/>".join(clean_pdf_text(line) for line in handover_text.splitlines() if line.strip())
    story.append(Paragraph(formatted_brief, brief_style))

    # Section 2: 24/7 3-Shift Employee Roster & Status
    # Section 2: 24/7 3-Shift Employee Roster & Status (With Summary Totals Row)
    story.append(Paragraph("2. 24/7 3-SHIFT EMPLOYEE ROSTER & ACTIVE STATUS", section_style))
    r_cols = [c for c in ["agent_id", "agent_name", "team", "Assigned_Shift", "Shift_Status", "primary_skill"] if c in roster_3s.columns]
    r_widths = [55, 65, 85, 100, 125, 110][:len(r_cols)]

    roster_tbl_df = roster_3s[r_cols].copy()
    off_cnt = int(roster_tbl_df["Shift_Status"].str.contains("Off|Holiday", na=False).sum()) if "Shift_Status" in roster_tbl_df.columns else 0
    act_cnt = len(roster_tbl_df) - off_cnt
    voice_cnt = int((roster_tbl_df["primary_skill"] == "Voice_Member_Eligibility").sum()) if "primary_skill" in roster_tbl_df.columns else 0
    claims_cnt = len(roster_tbl_df) - voice_cnt

    roster_total = {
        "agent_id": "TOTAL",
        "agent_name": f"{len(roster_tbl_df)} Staff",
        "team": f"{roster_tbl_df['team'].nunique()} Teams" if "team" in roster_tbl_df.columns else "-",
        "Assigned_Shift": f"{roster_tbl_df['Assigned_Shift'].nunique()} Shifts" if "Assigned_Shift" in roster_tbl_df.columns else "-",
        "Shift_Status": f"{act_cnt} Active | {off_cnt} Off",
        "primary_skill": f"{voice_cnt} Voice | {claims_cnt} Claims",
    }
    roster_tbl_df = pd.concat([roster_tbl_df, pd.DataFrame([{k: roster_total[k] for k in r_cols}])], ignore_index=True)
    story.append(_build_styled_table(roster_tbl_df, r_widths, has_total_row=True))
    story.append(Spacer(1, 8))

    # Section 3: Interval-by-Interval Live Mitigation Action Plan (With Summary Totals Row)
    story.append(Paragraph("3. INTERVAL-BY-INTERVAL LIVE RTA MITIGATION ACTION PLAN", section_style))
    i_cols = [
        c for c in [
            "Interval_EST",
            "Live_Call_Vol",
            "Available_Voice_Staff",
            "ErlangC_Required",
            "Reskill_Claims_to_Voice",
            "Voluntary_OT_Triggered",
            "Live_RTA_Action",
        ]
        if c in live_df.columns
    ]
    i_widths = [55, 50, 60, 55, 60, 55, 205][:len(i_cols)]
    clean_live_tbl = live_df[i_cols].rename(
        columns={
            "Interval_EST": "Time EST",
            "Live_Call_Vol": "Calls",
            "Available_Voice_Staff": "Voice Staff",
            "ErlangC_Required": "Required",
            "Reskill_Claims_to_Voice": "Reskilled",
            "Voluntary_OT_Triggered": "OT Staff",
            "Live_RTA_Action": "Live RTA Action",
        }
    )

    on_target_cnt = int((clean_live_tbl["Live RTA Action"] == "On Target (No Action)").sum()) if "Live RTA Action" in clean_live_tbl.columns else 0
    mitigated_cnt = len(clean_live_tbl) - on_target_cnt
    ot_hrs_tot = clean_live_tbl["OT Staff"].sum() * 0.5 if "OT Staff" in clean_live_tbl.columns else 0.0

    int_total = {
        "Time EST": f"TOTAL ({len(clean_live_tbl)})",
        "Calls": f"{int(clean_live_tbl['Calls'].sum()):,}" if "Calls" in clean_live_tbl.columns else "-",
        "Voice Staff": f"{int(clean_live_tbl['Voice Staff'].sum()):,}" if "Voice Staff" in clean_live_tbl.columns else "-",
        "Required": f"{int(clean_live_tbl['Required'].sum()):,}" if "Required" in clean_live_tbl.columns else "-",
        "Reskilled": f"{int(clean_live_tbl['Reskilled'].sum()):,}" if "Reskilled" in clean_live_tbl.columns else "-",
        "OT Staff": f"{int(clean_live_tbl['OT Staff'].sum())} ({ot_hrs_tot:.1f}h)" if "OT Staff" in clean_live_tbl.columns else "-",
        "Live RTA Action": f"{mitigated_cnt} Mitigated | {on_target_cnt} On Target",
    }
    clean_live_tbl = pd.concat([clean_live_tbl, pd.DataFrame([{k: int_total[k] for k in clean_live_tbl.columns}])], ignore_index=True)
    story.append(_build_styled_table(clean_live_tbl, i_widths, has_total_row=True))

    def _on_page(canvas, doc_obj):
        draw_letterhead_footer(canvas, doc_obj, cfg=cfg, watermark_text=watermark_txt)

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
