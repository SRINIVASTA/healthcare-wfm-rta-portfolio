import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

df_int = pd.read_csv("data/raw_interval_calls_claims.csv")
# Filter for the spike event day (2026-11-10)
spike_day = df_int[df_int["date"] == "2026-11-10"].reset_index(drop=True)

wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Intraday_Live_Monitor"

header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
header_font = Font(color="FFFFFF", bold=True, size=11)
red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
red_font = Font(color="9C0006", bold=True)
green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
green_font = Font(color="006100", bold=True)
thin_border = Border(
    left=Side(style="thin", color="D3D3D3"), right=Side(style="thin", color="D3D3D3"),
    top=Side(style="thin", color="D3D3D3"), bottom=Side(style="thin", color="D3D3D3")
)

ws["A1"] = "REAL-TIME ANALYST (RTA) INTRADAY QUEUE MONITOR — 2026-11-10 (+18% VOLUME SPIKE EVENT)"
ws["A1"].font = Font(bold=True, size=13, color="1F4E78")

headers = [
    "Interval (EST)", "Forecast Calls", "Actual Calls", "Call Variance %",
    "Forecast AHT", "Actual AHT", "Scheduled Agents", "Actual Staffed",
    "Staffing Gap", "Service Level %", "SLA Status (Target 80%)"
]
ws.append([])
ws.append(headers)

for cell in ws[3]:
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(horizontal="center", vertical="center")
    cell.border = thin_border

for idx, row in spike_day.iterrows():
    r = idx + 4
    ws[f"A{r}"] = row["interval_est"]
    ws[f"B{r}"] = int(row["forecast_call_volume"])
    ws[f"C{r}"] = int(row["actual_call_volume"])
    ws[f"D{r}"] = f"=ROUND((C{r}-B{r})/B{r}, 3)"
    ws[f"D{r}"].number_format = "0.0%"
    ws[f"E{r}"] = int(row["forecast_aht_sec"])
    ws[f"F{r}"] = int(row["actual_aht_sec"])
    ws[f"G{r}"] = int(row["scheduled_agents"])
    ws[f"H{r}"] = int(row["actual_staffed_agents"])
    ws[f"I{r}"] = f"=H{r}-G{r}"
    sl_val = row["service_level_pct"] / 100.0
    ws[f"J{r}"] = sl_val
    ws[f"J{r}"].number_format = "0.0%"
    ws[f"K{r}"] = f'=IF(J{r}>=0.80, "ON TARGET", "BREACH - RESKILL REQ")'

    for c_idx in range(1, 12):
        c = ws.cell(row=r, column=c_idx)
        c.border = thin_border
        c.alignment = Alignment(horizontal="center", vertical="center")

    # Highlight SLA breaches in Red and On-Target in Green
    status_cell = ws[f"K{r}"]
    sl_cell = ws[f"J{r}"]
    if sl_val < 0.80:
        status_cell.fill = red_fill
        status_cell.font = red_font
        sl_cell.fill = red_fill
        sl_cell.font = red_font
    else:
        status_cell.fill = green_fill
        status_cell.font = green_font
        sl_cell.fill = green_fill
        sl_cell.font = green_font

for col in ws.columns:
    ws.column_dimensions[get_column_letter(col[0].column)].width = 20

wb.save("02_rta_intraday_monitoring/Intraday_Queue_Tracker.xlsx")
print("Generated 02_rta_intraday_monitoring/Intraday_Queue_Tracker.xlsx!")
