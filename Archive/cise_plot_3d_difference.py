import webbrowser
import json
from html import escape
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
COMPARISONS = {
	"IEC": ("IEC 9-2", "Temp Stabilized"),
	"NEMA": ("NEMA PI", "Temp Stabilized"),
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
# Flat reference plane at zero difference, spanning the entire T/F field.
ZERO_PLANE_TRACE = go.Mesh3d(
	x=[0, 100, 100, 0],
	y=[0, 0, 100, 100],
	z=[0, 0, 0, 0],
	i=[0, 0],
	j=[1, 2],
	k=[2, 3],
	color="lightblue",
	opacity=0.4,
	showlegend=False,
	hoverinfo="skip",
	name="Zero reference plane",
)

dataframes = {
	name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
	for name, sheet_name in DATASET_SHEETS.items()
}

plot_data_by_measurement = {measurement: {} for measurement in MEASUREMENTS}
for measurement in MEASUREMENTS:
	for name, dataframe in dataframes.items():
		if measurement not in dataframe.columns or not {"F", "T"}.issubset(dataframe.columns):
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

motor_types = list(dict.fromkeys(
	name.partition(" - ")[0] for name in DATASET_SHEETS
))
motor_options = "".join(
	f'<option value="{escape(motor, quote=True)}">{escape(motor)}</option>'
	for motor in motor_types
)
measurement_options = "".join(
	f'<option value="{escape(measurement, quote=True)}">{escape(measurement)}</option>'
	for measurement in MEASUREMENTS
)
comparison_results = {measurement: {} for measurement in MEASUREMENTS}
summary_rows = []
figure = go.Figure()
for measurement in MEASUREMENTS:
	plot_data_by_name = plot_data_by_measurement[measurement]
	efficiencies = {
		name: {
			(float(row.T), float(row.F)): float(row.value)
			for row in plot_data.itertuples(index=False)
		}
		for name, plot_data in plot_data_by_name.items()
	}
	for motor in motor_types:
		comparison_results[measurement][motor] = {}
		for comparison, (first_method, second_method) in COMPARISONS.items():
			first = efficiencies.get(f"{motor} - {first_method}", {})
			second = efficiencies.get(f"{motor} - {second_method}", {})
			coordinates = sorted(first.keys() & second.keys())
			point_indices = {
				point: index for index, point in enumerate(coordinates)
			}
			triangles = [
				tuple(point_indices[point] for point in triangle)
				for triangle in SURFACE_TRIANGLES
				if all(point in point_indices for point in triangle)
			]
			differences = [first[point] - second[point] for point in coordinates]
			limit = max([1, *(abs(value) for value in differences)])
			trace = go.Mesh3d(
				x=[torque for torque, _ in coordinates],
				y=[speed for _, speed in coordinates],
				z=differences,
				i=[triangle[0] for triangle in triangles],
				j=[triangle[1] for triangle in triangles],
				k=[triangle[2] for triangle in triangles],
				name=f"{motor}: {first_method} - {second_method}",
				showlegend=True,
				intensity=differences,
				colorscale="RdYlGn",
				cmin=-limit,
				cmax=limit,
				showscale=True,
				colorbar={"title": f"{measurement} difference [pp]"},
				flatshading=True,
				hovertemplate=(
					"Torque: %{x:.1f}%<br>"
					"Speed: %{y:.1f}%<br>"
					f"{measurement} difference: %{{z:.2f}} pp<extra>%{{fullData.name}}</extra>"
				),
			)
			comparison_results[measurement][motor][comparison] = {
				"trace": trace.to_plotly_json(),
				"points": len(coordinates),
				"triangles": len(triangles),
				"limit": limit,
			}
			if differences:
				summary_rows.append({
					"measurement": measurement,
					"motor": motor,
					"comparison": comparison,
					"points": len(differences),
					"mean": sum(differences) / len(differences),
					"mean_abs": sum(abs(value) for value in differences) / len(differences),
					"max": max(differences),
					"min": min(differences),
				})

default_measurement_limit = max(
	1,
	*(
		result["limit"]
		for motor_results in comparison_results[MEASUREMENTS[0]].values()
		for result in motor_results.values()
	),
)

figure.update_layout(
	title=f"{MEASUREMENTS[0]} Difference by Torque and Speed",
	showlegend=True,
	height=850,
	margin={"l": 40, "r": 230, "t": 90, "b": 40},
	scene={
		"xaxis_title": "Relative Torque (T) [%]",
		"yaxis_title": "Relative Speed (S) [%]",
		"zaxis_title": f"{MEASUREMENTS[0]} Difference [pp]",
		"xaxis_range": [0, 110],
		"yaxis_range": [0, 110],
		"zaxis_range": [-default_measurement_limit, default_measurement_limit],
		# Flip the default camera so 0% sits in the front corner and 100%
		# recedes toward the back for both the Torque (x) and Speed (y) axes.
		"camera": {"eye": {"x": -1.5, "y": -1.5, "z": 1.25}},
	},
	legend={
		"title": "Comparison",
		"x": 1.02,
		"y": 1,
		"xanchor": "left",
		"yanchor": "top",
		"traceorder": "normal",
		"groupclick": "toggleitem",
	},
)
figure.add_trace(ZERO_PLANE_TRACE)

comparison_json = json.dumps(comparison_results).replace("<", "\\u003c")
zero_plane_json = json.dumps(ZERO_PLANE_TRACE.to_plotly_json()).replace("<", "\\u003c")

comparison_labels = {"IEC": "IEC 9-2 - Temp Stabilized", "NEMA": "NEMA PI - Temp Stabilized"}
summary_table_rows = "".join(
	f'<tr class="summary-row" data-measurement="{escape(row["measurement"], quote=True)}">'
	f"<td>{escape(row['motor'])}</td>"
	f"<td>{escape(comparison_labels[row['comparison']])}</td>"
	f"<td>{row['points']}</td>"
	f"<td>{row['mean']:+.2f}</td>"
	f"<td>{row['mean_abs']:.2f}</td>"
	f"<td>{row['max']:+.2f}</td>"
	f"<td>{row['min']:+.2f}</td>"
	"</tr>"
	for row in summary_rows
)
summary_table_html = f"""<table class="summary">
	<caption>Summary of selected measurement differences by motor and comparison (pp)</caption>
	<thead>
		<tr>
			<th>Motor</th>
			<th>Comparison</th>
			<th>Points</th>
			<th>Mean</th>
			<th>Mean |diff|</th>
			<th>Max</th>
			<th>Min</th>
		</tr>
	</thead>
	<tbody>
		{summary_table_rows}
	</tbody>
</table>"""

plot_html = figure.to_html(
	full_html=False,
	include_plotlyjs=True,
	config={"responsive": True},
)
report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<title>Motor Measurement Difference</title>
	<style>
		* {{ box-sizing: border-box; }}
		body {{ margin: 0; color: #20312e; background: #f2f6f3; font-family: "Segoe UI", sans-serif; }}
		main {{ max-width: 1500px; margin: 0 auto; padding: 1.5rem; }}
		h1 {{ margin: 0 0 1rem; font-family: Georgia, serif; font-size: 1.8rem; }}
		.selectors {{ display: flex; flex-wrap: wrap; gap: 1rem; margin-bottom: 1rem; }}
		label {{ display: grid; gap: 0.4rem; }}
		select {{ padding: 0.6rem; font: inherit; }}
		table.summary th, table.summary td {{ border: 1px solid #d7e0dc; padding: 0.5rem 0.75rem; text-align: right; }}
		table.summary th:first-child, table.summary td:first-child,
		table.summary th:nth-child(2), table.summary td:nth-child(2) {{ text-align: left; }}
		table.summary thead {{ background: #e4ece7; }}
		@media (max-width: 600px) {{ main {{ padding: 0.75rem; }} }}
	</style>
</head>
<body>
	<main>
		<h1>Motor Measurement Difference by Torque and Speed</h1>
		<div class="selectors">
			<label for="measurement">Measurement
				<select id="measurement">{measurement_options}</select>
			</label>
			<label for="motor-type">Motor type
				<select id="motor-type">{motor_options}</select>
			</label>
			<label for="comparison">Measurement comparison
				<select id="comparison">
					<option value="IEC">IEC: IEC 9-2 - Temp Stabilized</option>
					<option value="NEMA">NEMA: NEMA PI - Temp Stabilized</option>
				</select>
			</label>
		</div>
		<p id="comparison-status" role="status" aria-live="polite"></p>
		{plot_html}
		{summary_table_html}
		<section class="calculation" aria-label="Calculation">
			<p><strong>IEC:</strong> Difference = IEC 9-2 value - temperature-stabilized reference value for the selected measurement.
			IEC 9-2 is the standard IEC 61800-9-2 calculation method, which does not
			require temperature-stabilized testing.</p>
			<p><strong>NEMA:</strong> Difference = NEMA PI value - temperature-stabilized reference value for the selected measurement.
			NEMA PI is the standard NEMA calculation method (also not temperature-stabilized),
			compared against the same temperature-stabilized reference used for the IEC comparison.</p>
			<p>The temperature-stabilized reference is a temperature-stabilized measurement taken as a reference point
			for each motor; it is not itself a standardized (non-temperature-stabilized)
			calculation method like IEC 9-2 or NEMA PI, but provides a common, more
			accurate baseline against which both of those methods can be checked. Values
			are compared at matching torque (T) and speed (S, stored as F) operating
			points for the selected motor. Differences are reported as signed
				percentage points (pp): test-method value minus the temperature-stabilized
				reference value. Positive values mean the test-method value is higher.</p>
			<p>Surface triangles linearly connect measured differences at the seven
			standard operating points. Missing vertices are not filled in.</p>
		</section>
	</main>
	<script>
		const comparisons = {comparison_json};
		const zeroPlaneTrace = {zero_plane_json};
		const measurementSelect = document.getElementById("measurement");
		const motorSelect = document.getElementById("motor-type");
		const comparisonSelect = document.getElementById("comparison");
		const status = document.getElementById("comparison-status");
		const plot = document.querySelector(".js-plotly-plot");
		const baseLayout = JSON.parse(JSON.stringify(plot.layout));
		function updateComparison() {{
			const measurement = measurementSelect.value;
			const result = comparisons[measurement][motorSelect.value][comparisonSelect.value];
			const layout = JSON.parse(JSON.stringify(baseLayout));
			layout.title = {{text: `${{measurement}}: ${{result.trace.name}}`}};
			layout.scene.zaxis.title.text = `${{measurement}} Difference [pp]`;
			layout.scene.zaxis.range = [-result.limit, result.limit];
			document.querySelectorAll(".summary-row").forEach(row => {{
				row.hidden = row.dataset.measurement !== measurement;
			}});
			const traces = [zeroPlaneTrace, ...(result.points === 0 ? [] : [{{
				...result.trace,
				...(result.triangles === 0 ? {{
					type: "scatter3d", mode: "markers",
					marker: {{size: 6, color: result.trace.z, colorscale: "RdYlGn",
						cmin: -result.limit, cmax: result.limit, showscale: true,
						colorbar: {{title: `${{measurement}} difference [pp]`}}}},
				}} : {{}}),
			}}])];
			status.textContent = result.points === 0
				? "No shared operating points are available for this comparison."
				: `${{result.points}} shared operating points; ${{result.triangles}} surface triangles.`
					+ (result.triangles === 0 ? " Not enough matching vertices for a surface; showing measured points." : "");
			Plotly.react(plot, traces, layout, {{responsive: true}});
		}}
		motorSelect.addEventListener("change", updateComparison);
		comparisonSelect.addEventListener("change", updateComparison);
		measurementSelect.addEventListener("change", updateComparison);
		updateComparison();
	</script>
</body>
</html>
"""

report_path = Path("Reports") / "cise_plot_efficiency_3d_difference.html"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(report_html, encoding="utf-8")

print(
	f"Measurement report created: {report_path} "
	f"({len(motor_types)} motor types, {len(MEASUREMENTS)} measurements, "
	f"{len(COMPARISONS)} comparisons)"
)
webbrowser.open(report_path.resolve().as_uri())
