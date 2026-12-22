import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

# Styling helpers
header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
header_font = Font(color="FFFFFF", bold=True, size=11)
sub_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
thin_border = Border(
    left=Side(style="thin", color="D3D3D3"),
    right=Side(style="thin", color="D3D3D3"),
    top=Side(style="thin", color="D3D3D3"),
    bottom=Side(style="thin", color="D3D3D3")
)

def style_range(ws, min_col, min_row, max_col, max_row, is_header=False):
    for row in ws.iter_rows(min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col):
        for cell in row:
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if is_header:
                cell.fill = header_fill
                cell.font = header_font

# ==============================================================================
# 1. BUILD ErlangC_Staffing_Calculator.xlsx
# ==============================================================================
wb1 = openpyxl.Workbook()
ws1 = wb1.active
ws1.title = "Interval_Staffing_Model"

# Title & Global Parameters
ws1["A1"] = "US MEDICAID CONTACT CENTER - INTRADAY STAFFING & ERLANG C CALCULATOR"
ws1["A1"].font = Font(bold=True, size=14, color="1F4E78")

ws1["A3"] = "Target SLA (% in 20s):"
ws1["B3"] = 0.80
ws1["B3"].number_format = "0%"
ws1["B3"].fill = sub_fill

ws1["A4"] = "Planned Shrinkage (%):"
ws1["B4"] = 0.28
ws1["B4"].number_format = "0%"
ws1["B4"].fill = sub_fill

ws1["D3"] = "Max Occupancy Target:"
ws1["E3"] = 0.85
ws1["E3"].number_format = "0%"
ws1["E3"].fill = sub_fill

# Table Headers
headers_1 = [
    "Interval (EST)", "Forecast Call Vol", "Forecast AHT (Sec)",
    "Traffic Intensity (Erlangs)", "Min Base Agents (Occupancy)",
    "Erlang SLA Buffer (+Agents)", "Net In-Seat Agents Req",
    "Total Rostered Headcount (Incl. Shrinkage)"
]
ws1.append([])  # Row 5 blank
ws1.append(headers_1)  # Row 6
style_range(ws1, 1, 6, len(headers_1), 6, is_header=True)

# Sample Monday Intraday Curve (08:00 to 17:30 EST)
sample_intervals = [
    ("08:00", 65, 410), ("08:30", 90, 410), ("09:00", 135, 410), ("09:30", 165, 415),
    ("10:00", 195, 420), ("10:30", 210, 420), ("11:00", 190, 415), ("11:30", 160, 410),
    ("12:00", 130, 405), ("12:30", 125, 405), ("13:00", 150, 410), ("13:30", 180, 415),
    ("14:00", 195, 415), ("14:30", 185, 410), ("15:00", 160, 410), ("15:30", 135, 405),
    ("16:00", 105, 400), ("16:30", 80, 400), ("17:00", 55, 395), ("17:30", 35, 395)
]

for idx, (time_str, vol, aht) in enumerate(sample_intervals, start=7):
    ws1[f"A{idx}"] = time_str
    ws1[f"B{idx}"] = vol
    ws1[f"C{idx}"] = aht
    # Live Excel Formulas
    ws1[f"D{idx}"] = f"=ROUND((B{idx}*C{idx})/1800, 2)"
    ws1[f"E{idx}"] = f"=ROUNDUP(D{idx}/$E$3, 0)"
    ws1[f"F{idx}"] = f"=IF(D{idx}<5, 2, IF(D{idx}<15, 3, 4))"
    ws1[f"G{idx}"] = f"=E{idx}+F{idx}"
    ws1[f"H{idx}"] = f"=ROUNDUP(G{idx}/(1-$B$4), 0)"

style_range(ws1, 1, 7, len(headers_1), 26)

# Totals Row (Row 27)
ws1["A27"] = "TOTAL / PEAK"
ws1["B27"] = "=SUM(B7:B26)"
ws1["C27"] = "=AVERAGE(C7:C26)"
ws1["C27"].number_format = "0"
ws1["D27"] = "=MAX(D7:D26)"
ws1["G27"] = "=MAX(G7:G26)"
ws1["H27"] = "=MAX(H7:H26)"
style_range(ws1, 1, 27, len(headers_1), 27)
for col in range(1, 9):
    ws1.cell(row=27, column=col).font = Font(bold=True)
    ws1.cell(row=27, column=col).fill = sub_fill

for col in ws1.columns:
    ws1.column_dimensions[get_column_letter(col[0].column)].width = 22

wb1.save("01_scheduling_and_skilling/ErlangC_Staffing_Calculator.xlsx")

# ==============================================================================
# 2. BUILD Weekly_Shift_Roster_Matrix.xlsx (From skilling_matrix.csv)
# ==============================================================================
df_skill = pd.read_csv("01_scheduling_and_skilling/skilling_matrix.csv")
wb2 = openpyxl.Workbook()
ws2 = wb2.active
ws2.title = "Weekly_Agent_Roster"

ws2["A1"] = "WEEKLY MULTI-SKILL SHIFT ROSTER & BREAK SCHEDULE (US EST)"
ws2["A1"].font = Font(bold=True, size=14, color="1F4E78")

roster_headers = [
    "Agent ID", "Agent Name", "Team", "Primary Skill", "Secondary Skill",
    "Shift Window (EST)", "Lunch (30m)", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "Scheduled Days"
]
ws2.append([])
ws2.append(roster_headers)
style_range(ws2, 1, 3, len(roster_headers), 3, is_header=True)

shift_patterns = [
    ["ON", "ON", "ON", "ON", "ON", "OFF", "OFF"],
    ["ON", "ON", "ON", "ON", "ON", "OFF", "OFF"],
    ["OFF", "ON", "ON", "ON", "ON", "ON", "OFF"],
]

on_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
off_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")

for i, row in df_skill.iterrows():
    r_idx = i + 4
    shift_win = f"{row['shift_start_est']} - {row['shift_end_est']}"
    lunch = "12:00 EST" if row["shift_start_est"] == "08:00" else "13:30 EST"
    pattern = shift_patterns[i % 3]

    values = [
        row["agent_id"], row["agent_name"], row["team"],
        row["primary_skill"], row["secondary_skill"], shift_win, lunch
    ] + pattern + [f'=COUNTIF(H{r_idx}:N{r_idx}, "ON")']

    for c_idx, val in enumerate(values, start=1):
        cell = ws2.cell(row=r_idx, column=c_idx, value=val)
        cell.border = thin_border
        cell.alignment = Alignment(horizontal="center", vertical="center")
        if val == "ON":
            cell.fill = on_fill
            cell.font = Font(bold=True, color="375623")
        elif val == "OFF":
            cell.fill = off_fill
            cell.font = Font(color="C00000")

# Daily Coverage Summary Row at Bottom
sum_row = len(df_skill) + 4
ws2[f"A{sum_row}"] = "DAILY ACTIVE HEADCOUNT"
ws2[f"A{sum_row}"].font = Font(bold=True)
for col_idx in range(8, 15):
    col_let = get_column_letter(col_idx)
    c = ws2[f"{col_let}{sum_row}"]
    c.value = f'=COUNTIF({col_let}4:{col_let}{sum_row-1}, "ON")'
    c.font = Font(bold=True)
    c.fill = sub_fill
    c.alignment = Alignment(horizontal="center")

for col in ws2.columns:
    ws2.column_dimensions[get_column_letter(col[0].column)].width = 20

wb2.save("01_scheduling_and_skilling/Weekly_Shift_Roster_Matrix.xlsx")
print("Generated ErlangC_Staffing_Calculator.xlsx and Weekly_Shift_Roster_Matrix.xlsx!")
