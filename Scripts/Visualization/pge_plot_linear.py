import webbrowser
import json
from html import escape
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

FILENAME_DATA = "Data/motor_efficiency_import_data_all.xlsx"
DATASET_SHEETS = {
	"Induction Motor - Temp Stabilized": "IM Temp Stabilized",
	"Induction Motor - IEC 9-2": "IM IEC 9-2",
	"Induction Motor - NEMA PI": "IM NEMA PI",
	"Induction Motor Severe R1 - All": "IMSevere 10hp Rep 1 All",
	"Induction Motor Severe R1 - IEC 9-2": "IMSevere 10hp Rep 1 IEC 9-2",
	"Induction Motor Severe R1 - NEMA PI": "IMSevere 10hp Rep 1 NEMA PI",
	"Induction Motor Severe R2 - All": "IMSevere 10hp Rep 2 All",
	"Induction Motor Severe R2 - IEC 9-2": "IMSevere 10hp Rep 2 IEC 9-2",
	"Induction Motor Severe R2 - NEMA PI": "IMSevere 10hp Rep 2 NEMA PI",
	"SynRM - Temp Stabilized": "SynRM Temp Stabilized",
	"SynRM - IEC 9-2": "SynRM IEC 9-2",
	"SynRM - NEMA PI": "SynRM NEMA PI",
	"PMASynRM CISE - Temp Stabilized": "PMASynRM Temp Stabilized",
	"PMASynRM CISE - IEC 9-2": "PMASynRM IEC 9-2",
	"PMASynRM CISE - NEMA PI": "PMASynRM NEMA PI",
	"PMASynRM AE 10hp OEM 1 - All": "PMASynRM 10hp OEM 1 All",
	"PMASynRM AE 10hp OEM 1 - IEC 9-2": "PMASynRM 10hp OEM 1 IEC 9-2",
	"PMASynRM AE 10hp OEM 1 - NEMA PI": "PMASynRM 10hp OEM 1 NEMA PI",
	"PMASynRM AE 10hp OEM 2 - All": "PMASynRM 10hp OEM 2 All",
	"PMASynRM AE 10hp OEM 2 - IEC 9-2": "PMASynRM 10hp OEM 2 IEC 9-2",
	"PMASynRM AE 10hp OEM 2 - NEMA PI": "PMASynRM 10hp OEM 2 NEMA PI",
	"PMASynRM AE 10hp NonOEM 1 - All": "PMASynRM 10hp NonOEM 1 All",
	"PMASynRM AE 10hp NonOEM 1 - IEC 9-2": "PMASynRM 10hp NonOEM 1 IEC 9-2",
	"PMASynRM AE 10hp NonOEM 1 - NEMA PI": "PMASynRM 10hp NonOEM 1 NEMA PI",
	"PMASynRM AE 10hp NonOEM 2 - All": "PMASynRM 10hp NonOEM 2 All",
	"PMASynRM AE 10hp NonOEM 2 - IEC 9-2": "PMASynRM 10hp NonOEM 2 IEC 9-2",
	"PMASynRM AE 10hp NonOEM 2 - NEMA PI": "PMASynRM 10hp NonOEM 2 NEMA PI",
	"PMASynRM AE 20hp OEM 1 - All": "PMASynRM OEM 1 All",
	"PMASynRM AE 20hp OEM 1 - IEC 9-2": "PMASynRM OEM 1 IEC 9-2",
	"PMASynRM AE 20hp OEM 1 - NEMA PI": "PMASynRM OEM 1 NEMA PI",
	"PMASynRM AE 20hp OEM 2 - All": "PMASynRM OEM 2 All",
	"PMASynRM AE 20hp OEM 2 - IEC 9-2": "PMASynRM OEM 2 IEC 9-2",
	"PMASynRM AE 20hp OEM 2 - NEMA PI": "PMASynRM OEM 2 NEMA PI",
	"PMASynRM AE 20hp NonOEM 1 - All": "PMASynRM NonOEM 1 All",
	"PMASynRM AE 20hp NonOEM 1 - IEC 9-2": "PMASynRM NonOEM 1 IEC 9-2",
	"PMASynRM AE 20hp NonOEM 1 - NEMA PI": "PMASynRM NonOEM 1 NEMA PI",
	"PMASynRM AE 20hp NonOEM 2 - All": "PMASynRM NonOEM 2 All",
	"PMASynRM AE 20hp NonOEM 2 - IEC 9-2": "PMASynRM NonOEM 2 IEC 9-2",
	"PMASynRM AE 20hp NonOEM 2 - NEMA PI": "PMASynRM NonOEM 2 NEMA PI",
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
VALUE_MODES = ("Efficiency", "Losses Absolute", "Losses Relative")
PLOT_TITLE_SIZE = 34
MOTOR_TYPE_SYMBOLS = {
	"Induction Motor": "circle",
	"SynRM": "square",
	"PMASynRM": "diamond",
	"SMPMSM": "triangle-up",
	"SRM": "cross",
}
METHOD_COLORS = {
	"All": "#68757E",
	"Temp Stabilized": "#2878B5",
	"IEC 9-2": "#E07A24",
	"NEMA PI": "#14866D",
}

dataframes = {
	name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
	for name, sheet_name in DATASET_SHEETS.items()
}

measurement_by_point = {measurement: {} for measurement in MEASUREMENTS}
for name, dataframe in dataframes.items():
	if not {"F", "T"}.issubset(dataframe.columns):
		for measurement in MEASUREMENTS:
			measurement_by_point[measurement][name] = {}
		continue

	for measurement in MEASUREMENTS:
		if measurement not in dataframe.columns:
			measurement_by_point[measurement][name] = {}
			continue

		plot_data = dataframe[["F", "T", measurement]].apply(
			pd.to_numeric, errors="coerce"
		).dropna()
		plot_data = plot_data.drop_duplicates(subset=["F", "T"])
		measurement_by_point[measurement][name] = {
			(float(row.F), float(row.T)): float(row.value)
			for row in plot_data.rename(
				columns={measurement: "value"}
			).itertuples(index=False)
		}

operating_points = sorted(
	{
		point
		for datasets_by_name in measurement_by_point.values()
		for points in datasets_by_name.values()
		for point in points
	},
	reverse=True,
)
if not operating_points:
	raise ValueError(
		"No F/T operating points have measurement values in any dataframe."
	)

measurement_ranges = {}
for measurement, datasets_by_name in measurement_by_point.items():
	values = [
		value
		for points in datasets_by_name.values()
		for value in points.values()
	]
	measurement_ranges[measurement] = [
		max(0, min(values) - 2),
		min(100, max(values) + 2),
	] if values else [0, 100]

dataset_names = sorted(dataframes, reverse=True)
legend_ranks = {
	name: rank for rank, name in enumerate(sorted(dataframes))
}
figure = make_subplots(
	rows=len(operating_points),
	cols=1,
	shared_xaxes=False,
	shared_yaxes=True,
	vertical_spacing=min(0.04, 0.36 / len(operating_points)),
	subplot_titles=[
		f"<b>Relative Speed {frequency:g}% | Relative Torque {torque:g}%</b>"
		for frequency, torque in operating_points
	],
)


trace_measurements = []
trace_points = []
trace_values = {mode: [] for mode in VALUE_MODES}
for measurement in MEASUREMENTS:
	shown_in_legend = set()
	for row_index, point in enumerate(operating_points, start=1):
		for name in dataset_names:
			value = measurement_by_point[measurement][name].get(point)
			if value is None:
				continue
			motor_type = name.partition(" - ")[0]
			if motor_type.startswith(("Induction Motor", "Severe Induction Motor")):
				motor_type = "Induction Motor"
			elif motor_type.startswith("PMASynRM"):
				motor_type = "PMASynRM"
			method = name.partition(" - ")[2]
			figure.add_trace(
				go.Scatter(
					x=[value],
					y=[name],
					mode="markers",
					name=name,
					visible=measurement == MEASUREMENTS[0],
					legendgroup=name,
					legendrank=legend_ranks[name],
					showlegend=name not in shown_in_legend,
					marker={
						"symbol": MOTOR_TYPE_SYMBOLS[motor_type],
						"size": 11,
						"color": METHOD_COLORS[method],
					},
					hovertemplate=(
						f"{name}<br>{measurement}: %{{x:.2f}}%<extra></extra>"
					),
				),
				row=row_index,
				col=1,
			)
			trace_measurements.append(measurement)
			trace_points.append(row_index - 1)
			trace_values["Efficiency"].append(value)
			trace_values["Losses Absolute"].append(100 - value)
			baseline_method = "Temp Stabilized" if method == "All" else method
			baseline = measurement_by_point[measurement].get(
				f"Induction Motor - {baseline_method}", {}
			).get(point)
			trace_values["Losses Relative"].append(
				100 * ((100 - value) - (100 - baseline)) / (100 - baseline)
				if method != "Temp Stabilized" and baseline is not None and baseline != 100
				else None
			)
			shown_in_legend.add(name)

for row_index in range(1, len(operating_points) + 1):
	figure.update_xaxes(
		title_text=f"<b>{MEASUREMENTS[0]} [%]</b>",
		range=measurement_ranges[MEASUREMENTS[0]],
		gridcolor="#dfe5ec",
		row=row_index,
		col=1,
	)
	figure.update_yaxes(
		categoryorder="array",
		categoryarray=dataset_names,
		tickfont={"size": 10},
		gridcolor="#dfe5ec",
		row=row_index,
		col=1,
	)

measurement_options = "".join(
	f'<option value="{escape(measurement, quote=True)}">{escape(measurement)}</option>'
	for measurement in MEASUREMENTS
)
mode_options = "".join(
	f'<option value="{escape(mode, quote=True)}">{escape(mode)}</option>'
	for mode in VALUE_MODES
)

figure.update_layout(
	plot_bgcolor="rgba(0,0,0,0)",
	title={
		"text": f"<b>{MEASUREMENTS[0]} by Operating Point</b>",
		"font": {"size": PLOT_TITLE_SIZE},
		"x": 0.5,
		"y": 0.99,
		"yanchor": "top",
	},
	height=max(1400, 600 * len(operating_points)),
	margin={"l": 230, "r": 230, "t": 151, "b": 45, "autoexpand": False},
	legend={
		"title": "<b>Dataframe</b>",
		"x": 1.02,
		"y": 1,
		"xanchor": "left",
		"yanchor": "top",
		"traceorder": "normal",
		"groupclick": "togglegroup",
	},
)

plot_html = figure.to_html(
	full_html=False,
	include_plotlyjs="cdn",
	config={"responsive": True},
)
trace_data_json = json.dumps({
	"measurements": trace_measurements,
	"tracePoints": trace_points,
	"operatingPoints": operating_points,
	"datasets": dataset_names,
	"values": trace_values,
	"ranges": measurement_ranges,
	"axisCount": len(operating_points),
}).replace("<", "\\u003c")
report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<title>Motor Measurements by Operating Point</title>
	<style>
		* {{ box-sizing: border-box; }}
		body {{ margin: 0; color: #20312e; background: #f2f6f3; font-family: "Segoe UI", sans-serif; }}
		main {{ max-width: 1500px; margin: 0 auto; padding: 1.5rem; }}
		h1 {{ margin: 0 0 1rem; font-family: Georgia, serif; font-size: 1.8rem; font-weight: 700; }}
		.selectors {{ display: flex; flex-wrap: wrap; gap: 1rem; }}
		.selector {{ display: grid; gap: 0.35rem; }}
		select {{ min-height: 2.5rem; padding: 0.4rem; font: inherit; }}
		@media (max-width: 600px) {{ main {{ padding: 0.75rem; }} }}
	</style>
</head>
<body>
	<main>
		<h1>Motor Measurements by Operating Point</h1>
		<div class="selectors">
			<label class="selector">Measurement<select id="measurement">{measurement_options}</select></label>
			<label class="selector">X-axis value<select id="value-mode">{mode_options}</select></label>
			<label class="selector">Standard<select id="point-set"><option>All</option><option>IEC 9-2</option><option>NEMA PI</option></select></label>
		</div>
		{plot_html}
	</main>
	<script>
		const traceData = {trace_data_json};
		const measurementSelect = document.getElementById("measurement");
		const modeSelect = document.getElementById("value-mode");
		const pointSetSelect = document.getElementById("point-set");
		const plot = document.querySelector(".js-plotly-plot");
		function leftAlignRows() {{
			const labels = [...plot.querySelectorAll(".yaxislayer-above .ytick text")];
			if (!labels.length) return;
			const maxWidth = Math.max(...labels.map(label => label.getBBox().width));
			const rightEdge = Math.min(...labels.map(label => Number(label.getAttribute("x"))));
			const leftEdge = Math.max(4, rightEdge - maxWidth - 8);
			for (const label of labels) {{
				label.setAttribute("text-anchor", "start");
				label.setAttribute("x", leftEdge);
			}}
		}}
		plot.on("plotly_afterplot", leftAlignRows);
		const pointSets = {{
			"IEC 9-2": [[90, 100], [90, 50], [50, 100], [50, 50], [50, 25], [25, 100], [25, 50], [25, 25]],
			"NEMA PI": [[100, 100], [90, 100], [79, 62], [60, 36], [44, 19]],
		}};
		function motorFamily(name) {{
			return name.split(" ")[0];
		}}

		function buildGroupSeparators(datasets, selectedRows) {{
			const rowCount = selectedRows.filter(Boolean).length;
			const spacing = Math.min(0.04, 0.36 / Math.max(rowCount, 1));
			const rowHeight = (1 - spacing * (rowCount - 1)) / Math.max(rowCount, 1);
			const selectedFamilies = new Set(datasets.map(motorFamily));
			const categoryDatasets = traceData.datasets;
			const shapes = [];
			let displayedRow = 0;
			for (let rowIndex = 0; rowIndex < selectedRows.length; rowIndex++) {{
				if (!selectedRows[rowIndex]) continue;
				const top = 1 - displayedRow * (rowHeight + spacing);
				const bottom = top - rowHeight;
				const xref = rowIndex === 0 ? "x domain" : "x" + (rowIndex + 1) + " domain";
				for (let datasetIndex = 0; datasetIndex < categoryDatasets.length - 1; datasetIndex++) {{
					const currentFamily = motorFamily(categoryDatasets[datasetIndex]);
					const nextFamily = motorFamily(categoryDatasets[datasetIndex + 1]);
					if (currentFamily === nextFamily || !selectedFamilies.has(currentFamily) || !selectedFamilies.has(nextFamily)) continue;
					const y = bottom + ((datasetIndex + 1) / categoryDatasets.length) * rowHeight;
					shapes.push({{
						type: "line",
						xref,
						yref: "paper",
						x0: 0,
						x1: 1,
						y0: y,
						y1: y,
						line: {{ color: "#46534f", width: 1.5 }},
						layer: "above",
					}});
				}}
				displayedRow++;
			}}
			return shapes;
		}}

		function updatePlot() {{
			const measurement = measurementSelect.value;
			const excludedMethod = pointSetSelect.value === "IEC 9-2" ? "NEMA PI" :
				pointSetSelect.value === "NEMA PI" ? "IEC 9-2" : null;
			const selectedDatasets = traceData.datasets.filter(name =>
				!excludedMethod || (
					!name.endsWith(` - ${{excludedMethod}}`) && !name.endsWith(" - All")
				)
			);
			const selectedDatasetNames = new Set(selectedDatasets);
			const selectedPoints = pointSets[pointSetSelect.value];
			const selectedRows = traceData.operatingPoints.map(([frequency, torque]) =>
				!selectedPoints || selectedPoints.some(point => point[0] === frequency && point[1] === torque)
			);
			const isEfficiency = measurement.endsWith("efficiency");
			for (const option of modeSelect.options) {{
				option.disabled = !isEfficiency && option.value !== "Efficiency";
			}}
			if (!isEfficiency) modeSelect.value = "Efficiency";
			const mode = modeSelect.value;
			const values = traceData.values[mode];
			const visible = values.map((value, index) =>
				traceData.measurements[index] === measurement && value !== null &&
				selectedRows[traceData.tracePoints[index]] && selectedDatasetNames.has(plot.data[index].name)
			);
			const rowsWithData = selectedRows.map((isSelected, rowIndex) =>
				isSelected && visible.some((isVisible, index) =>
					isVisible && traceData.tracePoints[index] === rowIndex
				)
			);
			const legendNames = new Set();
			const showlegend = visible.map((isVisible, index) => {{
				const name = plot.data[index].name;
				if (!isVisible || legendNames.has(name)) return false;
				legendNames.add(name);
				return true;
			}});
			const selectedValues = values.filter((value, index) => visible[index]);
			const range = mode === "Efficiency" ? traceData.ranges[measurement] :
				selectedValues.length ? [Math.min(...selectedValues) - 2, Math.max(...selectedValues) + 2] : [0, 100];
			const label = mode === "Efficiency" ? measurement : `${{measurement}} - ${{mode}}`;
			const plotLabel = mode === "Losses Relative" ? "Relative Losses" :
				mode === "Losses Absolute" ? "Absolute Losses" : label;
			const hoverLabel = mode === "Losses Absolute" ? "Absolute Losses" : label;
			const title = mode === "Losses Relative" ? "Relative Loss compared to Induction Motor" :
				`${{plotLabel}} by Operating Point`;
			const rowCount = rowsWithData.filter(Boolean).length;
			const spacing = Math.min(0.04, 0.36 / Math.max(rowCount, 1));
			const rowHeight = (1 - spacing * (rowCount - 1)) / Math.max(rowCount, 1);
			const layout = {{"title.text": `<b>${{title}}</b>`, height: Math.max(1400, 600 * rowCount)}};
			layout.shapes = buildGroupSeparators(selectedDatasets, rowsWithData);
			let displayedRow = 0;
			for (let index = 1; index <= traceData.axisCount; index++) {{
				const axis = index === 1 ? "xaxis" : `xaxis${{index}}`;
				const yaxis = index === 1 ? "yaxis" : `yaxis${{index}}`;
				const selected = rowsWithData[index - 1];
				layout[`${{axis}}.title.text`] = `<b>${{plotLabel}} [%]</b>`;
				layout[`${{axis}}.range`] = range;
				layout[`${{axis}}.visible`] = selected;
				layout[`${{yaxis}}.visible`] = selected;
				layout[`${{yaxis}}.categoryarray`] = selectedDatasets;
				layout[`${{yaxis}}.range`] = [-0.5, traceData.datasets.length - 0.5];
				layout[`annotations[${{index - 1}}].visible`] = selected;
				if (selected) {{
					const top = 1 - displayedRow * (rowHeight + spacing);
					layout[`${{yaxis}}.domain`] = [top - rowHeight, top];
					layout[`annotations[${{index - 1}}].y`] = top;
					displayedRow++;
				}} else {{
					layout[`${{yaxis}}.domain`] = [0, 0];
				}}
			}}
			Plotly.update(plot, {{
				x: values.map(value => [value]),
				visible,
				showlegend,
				hovertemplate: plot.data.map(trace => `${{trace.name}}<br>${{hoverLabel}}: %{{x:.2f}}%<extra></extra>`),
			}}, layout);
		}}

		function updateRowsFromVisibleTraces() {{
			const rowsWithData = traceData.operatingPoints.map((_, rowIndex) =>
				plot.data.some((trace, index) =>
					traceData.tracePoints[index] === rowIndex &&
					trace.visible !== false && trace.visible !== "legendonly" &&
					Array.isArray(trace.x) &&
					trace.x.some(value => value !== null && Number.isFinite(Number(value)))
				)
			);
			const visibleDatasetNames = new Set(
				plot.data
					.filter(trace => trace.visible !== false && trace.visible !== "legendonly")
					.map(trace => trace.name)
			);
			const selectedDatasets = traceData.datasets.filter(name => visibleDatasetNames.has(name));
			const rowCount = rowsWithData.filter(Boolean).length;
			const spacing = Math.min(0.04, 0.36 / Math.max(rowCount, 1));
			const rowHeight = (1 - spacing * (rowCount - 1)) / Math.max(rowCount, 1);
			const layout = {{ height: Math.max(1400, 600 * rowCount) }};
			layout.shapes = buildGroupSeparators(selectedDatasets, rowsWithData);
			let displayedRow = 0;
			for (let index = 1; index <= traceData.axisCount; index++) {{
				const axis = index === 1 ? "xaxis" : `xaxis${{index}}`;
				const yaxis = index === 1 ? "yaxis" : `yaxis${{index}}`;
				const selected = rowsWithData[index - 1];
				layout[`${{axis}}.visible`] = selected;
				layout[`${{yaxis}}.visible`] = selected;
				layout[`annotations[${{index - 1}}].visible`] = selected;
				if (selected) {{
					const top = 1 - displayedRow * (rowHeight + spacing);
					layout[`${{yaxis}}.domain`] = [top - rowHeight, top];
					layout[`annotations[${{index - 1}}].y`] = top;
					displayedRow++;
				}} else {{
					layout[`${{yaxis}}.domain`] = [0, 0];
				}}
			}}
			Plotly.relayout(plot, layout);
		}}

		measurementSelect.addEventListener("change", updatePlot);
		modeSelect.addEventListener("change", updatePlot);
		pointSetSelect.addEventListener("change", updatePlot);
		plot.on("plotly_legendclick", () => setTimeout(updateRowsFromVisibleTraces, 0));
		plot.on("plotly_legenddoubleclick", () => setTimeout(updateRowsFromVisibleTraces, 0));
		updatePlot();
	</script>
</body>
</html>
"""

report_path = Path("Reports") / "All Data" / "pge_plot_linear.html"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(report_html, encoding="utf-8")

print(
	f"Measurement report created: {report_path} "
	f"({len(operating_points)} operating points, {len(dataset_names)} dataframes)"
)
webbrowser.open(report_path.resolve().as_uri())