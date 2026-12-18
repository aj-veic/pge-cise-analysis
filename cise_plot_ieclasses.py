import webbrowser
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

FILENAME_DATA = "Data/motor_efficiency_import_data_cise.xlsx"
DATASET_SHEETS = {
	"Induction Motor - Temp Stabilized": "IM Temp Stabilized",
	"Induction Motor - IEC 9-2": "IM IEC 9-2",
	"Induction Motor - NEMA PI": "IM NEMA PI",
	"SynRM - Temp Stabilized": "SynRM Temp Stabilized",
	"SynRM - IEC 9-2": "SynRM IEC 9-2",
	"SynRM - NEMA PI": "SynRM NEMA PI",
	"PMASynRM - Temp Stabilized": "PMASynRM Temp Stabilized",
	"PMASynRM - IEC 9-2": "PMASynRM IEC 9-2",
	"PMASynRM - NEMA PI": "PMASynRM NEMA PI",
	"SMPMSM - Temp Stabilized": "SMPMSM Temp Stabilized",
	"SMPMSM - IEC 9-2": "SMPMSM IEC 9-2",
	"SMPMSM - NEMA PI": "SMPMSM NEMA PI",
	"SRM - Temp Stabilized": "SRM Temp Stabilized",
	"SRM - IEC 9-2": "SRM IEC 9-2",
	"SRM - NEMA PI": "SRM NEMA PI",
}
METHOD_COLORS = {
	"Temp Stabilized": "#2878B5",
	"IEC 9-2": "#E07A24",
	"NEMA PI": "#14866D",
}
METHOD_SYMBOLS = {
	"Temp Stabilized": "circle",
	"IEC 9-2": "square",
	"NEMA PI": "diamond",
}


def main():
	dataframes = {
		name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
		for name, sheet_name in DATASET_SHEETS.items()
	}
	measurements = {}
	for name, dataframe in dataframes.items():
		if not {"F", "T", "Motor efficiency"}.issubset(dataframe.columns):
			continue
		plot_data = dataframe[["F", "T", "Motor efficiency"]].apply(
			pd.to_numeric, errors="coerce"
		).dropna().drop_duplicates(subset=["F", "T"])
		motor, _, method = name.partition(" - ")
		for frequency, torque, efficiency in plot_data.itertuples(index=False, name=None):
			point = (float(frequency), float(torque))
			measurements.setdefault(point, {}).setdefault(method, []).append(
				(motor, float(efficiency))
			)

	operating_points = sorted(measurements, reverse=True)
	if not operating_points:
		raise ValueError("No operating points have motor efficiency values.")
	default_point = (90, 100) if (90, 100) in measurements else operating_points[0]
	efficiency_ranges = {}
	for point, methods in measurements.items():
		values = [efficiency for entries in methods.values() for motor, efficiency in entries]
		efficiency_ranges[point] = [min(92.4, *values) - 1, max(93.1, *values) + 1]
	band_bottom = min(bounds[0] for bounds in efficiency_ranges.values())
	band_top = max(bounds[1] for bounds in efficiency_ranges.values())

	figure = go.Figure()
	for bottom, top, color in (
		(band_bottom, 92.4, "rgba(224, 122, 36, 0.22)"),
		(92.4, 93.1, "rgba(242, 205, 64, 0.35)"),
		(93.1, band_top, "rgba(20, 134, 109, 0.22)"),
	):
		figure.add_hrect(y0=bottom, y1=top, fillcolor=color, line_width=0, layer="below")
	for threshold in (92.4, 93.1):
		figure.add_hline(y=threshold, line_color="#596660", line_width=1)
	for label, position, anchor in (
		("IE3", 92.4, "top"),
		("IE4", (92.4 + 93.1) / 2, "middle"),
		("IE5", 93.1, "bottom"),
	):
		figure.add_annotation(
			xref="paper", x=1, xanchor="right", yref="y", y=position,
			yanchor=anchor, text=f"<b>{label}</b>", showarrow=False,
		)
	trace_points = []
	for point in operating_points:
		for method, values in measurements[point].items():
			figure.add_trace(go.Scatter(
				x=[motor for motor, efficiency in values],
				y=[efficiency for motor, efficiency in values],
				mode="markers",
				name=method,
				visible=point == default_point,
				marker={
					"color": METHOD_COLORS[method],
					"symbol": METHOD_SYMBOLS[method],
					"size": 12,
				},
				hovertemplate="%{x}<br>Motor efficiency: %{y:.2f}%<extra>%{fullData.name}</extra>",
			))
			trace_points.append(point)

	buttons = []
	for frequency, torque in operating_points:
		point = (frequency, torque)
		label = f"Speed {frequency:g}% | Torque {torque:g}%"
		buttons.append({
			"label": label,
			"method": "update",
			"args": [
				{"visible": [trace_point == point for trace_point in trace_points]},
				{"title.text": f"Motor Efficiency: {label}"},
			],
		})

	default_index = operating_points.index(default_point)
	figure.update_layout(
		title={"text": f"Motor Efficiency: {buttons[default_index]['label']}", "x": 0.5},
		xaxis={"title": "Motor", "categoryorder": "array", "categoryarray": [
			"Induction Motor", "SynRM", "PMASynRM", "SMPMSM", "SRM"
		]},
		yaxis={"title": "Motor efficiency [%]", "ticksuffix": "%", "range": [band_bottom, band_top]},
		legend={"title": "Method"},
		updatemenus=[{"buttons": buttons, "active": default_index, "x": 0, "y": 1.16, "xanchor": "left"}],
		margin={"l": 70, "r": 40, "t": 140, "b": 80},
		height=600,
	)

	report_path = Path("Reports") / "cise_plot_ieclasses.html"
	report_path.parent.mkdir(parents=True, exist_ok=True)
	figure.write_html(report_path, include_plotlyjs="cdn", config={"responsive": True})
	print(f"Motor efficiency report created: {report_path}")
	webbrowser.open(report_path.resolve().as_uri())


if __name__ == "__main__":
	main()