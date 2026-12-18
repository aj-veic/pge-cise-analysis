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
MEASUREMENTS = (
	"Motor efficiency",
	"Drive efficiency",
	"System efficiency",
	"Motor power factor",
	"Drive power factor",
)
METHOD_COLORS = {
	"Temp Stabilized": "#2878B5",
	"IEC 9-2": "#E07A24",
	"NEMA PI": "#14866D",
}
# Triangulation for the seven standard T/F operating points.
SURFACE_TRIANGLES = (
	((25, 25), (50, 25), (50, 50)),
	((50, 25), (100, 90), (50, 50)),
	((100, 90), (100, 100), (50, 50)),
	((100, 100), (50, 90), (50, 50)),
	((50, 90), (25, 50), (50, 50)),
	((25, 50), (25, 25), (50, 50)),
)

dataframes = {
	name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
	for name, sheet_name in DATASET_SHEETS.items()
}

plot_data_by_measurement = {measurement: {} for measurement in MEASUREMENTS}
for name, dataframe in dataframes.items():
	if not {"F", "T"}.issubset(dataframe.columns):
		continue

	for measurement in MEASUREMENTS:
		if measurement not in dataframe.columns:
			continue

		plot_data = dataframe[["T", "F", measurement]].apply(
			pd.to_numeric, errors="coerce"
		).dropna()
		plot_data = plot_data.drop_duplicates(subset=["T", "F"])
		if not plot_data.empty:
			plot_data_by_measurement[measurement][name] = plot_data.rename(
				columns={measurement: "value"}
			)

if not any(plot_data_by_measurement.values()):
	raise ValueError(
		"No T/F operating points have measurement values in any dataframe."
	)

dataset_names = list(reversed(DATASET_SHEETS))
legend_ranks = {
	name: rank for rank, name in enumerate(DATASET_SHEETS)
}
measurement_ranges = {}
for measurement, data_by_name in plot_data_by_measurement.items():
	values = [
		float(value)
		for plot_data in data_by_name.values()
		for value in plot_data["value"]
	]
	measurement_ranges[measurement] = [
		max(0, min(values) - 2),
		min(100, max(values) + 2),
	] if values else [0, 100]

figure = go.Figure()
trace_measurements = []
for measurement in MEASUREMENTS:
	for name in dataset_names:
		plot_data = plot_data_by_measurement[measurement].get(name)
		if plot_data is None:
			continue
		motor_type = name.partition(" - ")[0]
		method = name.partition(" - ")[2]
		value_by_point = {
			(float(row.T), float(row.F)): float(row.value)
			for row in plot_data.itertuples(index=False)
		}
		coordinates = list(value_by_point)
		point_indices = {
			point: index for index, point in enumerate(coordinates)
		}
		triangles = [
			tuple(point_indices[point] for point in triangle)
			for triangle in SURFACE_TRIANGLES
			if all(point in point_indices for point in triangle)
		]
		if not triangles:
			continue
		figure.add_trace(
			go.Mesh3d(
				x=[torque for torque, _ in coordinates],
				y=[speed for _, speed in coordinates],
				z=list(value_by_point.values()),
				i=[triangle[0] for triangle in triangles],
				j=[triangle[1] for triangle in triangles],
				k=[triangle[2] for triangle in triangles],
				name=name,
				showlegend=True,
				legendgroup=motor_type,
				legendrank=legend_ranks[name],
				color=METHOD_COLORS[method],
				opacity=0.7,
				flatshading=True,
				visible=measurement == MEASUREMENTS[0],
				hovertemplate=(
					f"{name}<br>"
					"Torque: %{x:.1f}%<br>"
					"Speed: %{y:.1f}%<br>"
					f"{measurement}: %{{z:.2f}}%<extra></extra>"
				),
			)
		)
		trace_measurements.append(measurement)

if not figure.data:
	raise ValueError(
		"No complete operating-point triangles are available to plot."
	)

measurement_buttons = [
	{
		"label": measurement,
		"method": "update",
		"args": [
			{"visible": [name == measurement for name in trace_measurements]},
			{
				"title": f"{measurement} by Torque and Speed",
				"scene.zaxis.title.text": f"{measurement} [%]",
				"scene.zaxis.range": measurement_ranges[measurement],
			},
		],
	}
	for measurement in MEASUREMENTS
]

figure.update_layout(
	title=f"{MEASUREMENTS[0]} by Torque and Speed",
	showlegend=True,
	height=850,
	margin={"l": 40, "r": 230, "t": 90, "b": 40},
	updatemenus=[{
		"buttons": measurement_buttons,
		"direction": "down",
		"showactive": True,
		"x": 0,
		"y": 1.12,
	}],
	scene={
		"xaxis_title": "Relative Torque (T) [%]",
		"yaxis_title": "Relative Speed (S) [%]",
		"zaxis_title": f"{MEASUREMENTS[0]} [%]",
		"xaxis_range": [0, 110],
		"yaxis_range": [0, 110],
		"zaxis_range": measurement_ranges[MEASUREMENTS[0]],
	},
	legend={
		"title": "Motor Type - Test Method",
		"x": 1.02,
		"y": 1,
		"xanchor": "left",
		"yanchor": "top",
		"traceorder": "normal",
		"groupclick": "toggleitem",
	},
)

plot_html = figure.to_html(
	full_html=False,
	include_plotlyjs="cdn",
	config={"responsive": True},
)
report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<title>Motor Measurements by Torque and Speed</title>
	<style>
		* {{ box-sizing: border-box; }}
		body {{ margin: 0; color: #20312e; background: #f2f6f3; font-family: "Segoe UI", sans-serif; }}
		main {{ max-width: 1500px; margin: 0 auto; padding: 1.5rem; }}
		h1 {{ margin: 0 0 1rem; font-family: Georgia, serif; font-size: 1.8rem; }}
		@media (max-width: 600px) {{ main {{ padding: 0.75rem; }} }}
	</style>
</head>
<body>
	<main>
		<h1>Motor Measurements by Torque and Speed</h1>
		{plot_html}
	</main>
</body>
</html>
"""

report_path = Path("Reports") / "cise_plot_efficiency_3d.html"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(report_html, encoding="utf-8")

print(
	f"Measurement report created: {report_path} "
	f"({sum(len(data) for datasets in plot_data_by_measurement.values() for data in datasets.values())} measurement values, "
	f"{len(dataset_names)} dataframes)"
)
webbrowser.open(report_path.resolve().as_uri())
