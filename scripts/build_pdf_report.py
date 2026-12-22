# scripts/build_pdf_report.py
import os
import sys
import importlib.util
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
from fpdf import FPDF

_lh_path = os.path.join(os.path.dirname(__file__), "letterhead_config.py")
_spec = importlib.util.spec_from_file_location("letterhead_config", _lh_path)
_lh_mod = importlib.util.module_from_spec(_spec)
sys.modules["letterhead_config"] = _lh_mod
_spec.loader.exec_module(_lh_mod)
LETTERHEAD = _lh_mod.LETTERHEAD


def _clean(val) -> str:
    """Strips emojis/non-latin-1 characters so standard PDF fonts render cleanly."""
    return str(val).encode("latin-1", "ignore").decode("latin-1").strip()


class LetterheadPDF(FPDF):
    def header(self):
        r, g, b = LETTERHEAD["primary_rgb"]
        ar, ag, ab = LETTERHEAD["accent_rgb"]

        self.set_fill_color(r, g, b)
        self.rect(0, 0, 210, 32, style="F")

        text_x = 12
        if os.path.exists(LETTERHEAD["logo_path"]):
            self.image(LETTERHEAD["logo_path"], x=12, y=5, h=22)
            text_x = 38

        self.set_xy(text_x, 6)
        self.set_font("Helvetica", "B", 15)
        self.set_text_color(255, 255, 255)
        self.cell(0, 7, _clean(LETTERHEAD["company_name"]), ln=True)

        self.set_x(text_x)
        self.set_font("Helvetica", "", 9)
        self.set_text_color(203, 213, 225)
        self.cell(0, 5, _clean(LETTERHEAD["tagline"]), ln=True)

        self.set_x(text_x)
        self.set_font("Helvetica", "", 8)
        self.cell(0, 4, _clean(f"{LETTERHEAD['address_line_1']}  |  {LETTERHEAD['contact_line']}"), ln=True)

        self.set_draw_color(ar, ag, ab)
        self.set_line_width(0.8)
        self.line(0, 32, 210, 32)
        self.ln(10)

    def footer(self):
        self.set_y(-14)
        self.set_draw_color(203, 213, 225)
        self.set_line_width(0.3)
        self.line(10, self.get_y(), 200, self.get_y())
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(140, 8, _clean(LETTERHEAD["footer_notice"]), align="L")
        self.cell(50, 8, f"Page {self.page_no()} of {{nb}}", align="R")


def generate_letterhead_pdf(
    selected_date: str,
    handover_text: str,
    roster_3s: pd.DataFrame,
    live_df: pd.DataFrame
) -> bytes:
    pdf = LetterheadPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    now_est = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %I:%M %p EST")
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%I:%M %p IST")

    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, f"24/7 WFM & RTA Shift Handover Report - Date: {selected_date}", ln=True)

    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 5, f"Generated: {now_est} ({now_ist})", ln=True)
    pdf.ln(3)

    # Section 1: Executive Handover Summary
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "  1. EXECUTIVE SHIFT HANDOVER SUMMARY", ln=True, fill=True)
    pdf.ln(2)

    pdf.set_font("Courier", "", 8.5)
    pdf.set_text_color(30, 41, 59)
    pdf.multi_cell(0, 4.5, _clean(handover_text))
    pdf.ln(4)

    # Section 2: 24/7 3-Shift Roster & Status
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "  2. 24/7 3-SHIFT EMPLOYEE ROSTER & STATUS", ln=True, fill=True)
    pdf.ln(2)

    roster_cols = ["agent_id", "agent_name", "Assigned_Shift", "Shift_Status", "primary_skill"]
    avail_r = [c for c in roster_cols if c in roster_3s.columns]
    widths_r = [24, 28, 45, 53, 40][:len(avail_r)]

    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    for col, w in zip(avail_r, widths_r):
        pdf.cell(w, 6, _clean(col.replace("_", " ").title()), border=1, fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 7.5)
    pdf.set_text_color(15, 23, 42)
    for _, row in roster_3s.iterrows():
        for col, w in zip(avail_r, widths_r):
            pdf.cell(w, 5.5, _clean(row[col])[:28], border=1)
        pdf.ln()
    pdf.ln(4)

    # Section 3: Interval-by-Interval Live Mitigation Action Plan
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 7, "  3. INTERVAL-BY-INTERVAL LIVE RTA MITIGATION PLAN", ln=True, fill=True)
    pdf.ln(2)

    int_cols = ["Interval_EST", "Live_Call_Vol", "Available_Voice_Staff", "ErlangC_Required", "Reskill_Claims_to_Voice", "Voluntary_OT_Triggered", "Live_RTA_Action"]
    avail_i = [c for c in int_cols if c in live_df.columns]
    widths_i = [22, 20, 22, 22, 22, 20, 62][:len(avail_i)]
    headers_i = ["Time EST", "Calls", "Base Staff", "Required", "Reskilled", "OT Hrs", "RTA Action"]

    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    for h_txt, w in zip(headers_i[:len(avail_i)], widths_i):
        pdf.cell(w, 6, h_txt, border=1, fill=True, align="C" if w < 30 else "L")
    pdf.ln()

    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(15, 23, 42)
    for _, row in live_df.iterrows():
        for col, w in zip(avail_i, widths_i):
            pdf.cell(w, 5, _clean(row[col])[:36], border=1, align="C" if w < 30 else "L")
        pdf.ln()

    return bytes(pdf.output())
