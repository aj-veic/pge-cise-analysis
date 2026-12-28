import webbrowser
import json
from html import escape
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go

FILENAME_DATA = "Data/motor_efficiency_import_data_ae.xlsx"
DATASET_SHEETS = {
	"Syn 20 hp - Replicate 1 - All Points": "Syn Replicate 1 All Points",
	"Syn 20 hp - Replicate 1 - IEC": "Syn Replicate 1 IEC Points",
	"Syn 20 hp - Replicate 1 - NEMA": "Syn Replicate 1 NEMA Points",
	"Syn 20 hp - Replicate 2 - All Points": "Syn Replicate 2 All Points",
	"Syn 20 hp - Replicate 2 - IEC": "Syn Replicate 2 IEC Points",
	"Syn 20 hp - Replicate 2 - NEMA": "Syn Replicate 2 NEMA Points",
	"Syn 20 hp - Replicate 3 - All Points": "Syn Replicate 3 All Points",
	"Syn 20 hp - Replicate 3 - IEC": "Syn Replicate 3 IEC Points",
	"Syn 20 hp - Replicate 3 - NEMA": "Syn Replicate 3 NEMA Points",
	"Syn 20 hp - Replicate 4 - All Points": "Syn Replicate 4 All Points",
	"Syn 20 hp - Replicate 4 - IEC": "Syn Replicate 4 IEC Points",
	"Syn 20 hp - Replicate 4 - NEMA": "Syn Replicate 4 NEMA Points",
}
MEASUREMENTS = (
	"Motor efficiency",
	"Motor losses",
	"Drive efficiency",
	"System efficiency",
	"Motor power factor",
	"Drive power factor",
)

dataframes = {
	name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
	for name, sheet_name in DATASET_SHEETS.items()
}

dataset_options = "".join(
	f'<option value="{escape(name, quote=True)}">{escape(name)}</option>'
	for name in DATASET_SHEETS
)
measurement_options = "".join(
	f'<option value="{escape(measurement, quote=True)}">{escape(measurement)}</option>'
	for measurement in MEASUREMENTS
)

measurement_data = {}
for name, dataframe in dataframes.items():
	measurement_data[name] = {}
	for measurement in MEASUREMENTS:
		source = "Motor efficiency" if measurement == "Motor losses" else measurement
		if source not in dataframe.columns or not {"F", "T"}.issubset(dataframe.columns):
			measurement_data[name][measurement] = []
			continue

		plot_data = dataframe.dropna(
			subset=["F", "T", source]
		)[["F", "T", source]].rename(
			columns={source: "value"}
		)
		if measurement == "Motor losses":
			plot_data["value"] = 100 - pd.to_numeric(plot_data["value"], errors="coerce")
			plot_data = plot_data.dropna(subset=["value"])
		measurement_data[name][measurement] = json.loads(
			plot_data.to_json(orient="records")
		)

measurement_json = json.dumps(measurement_data, separators=(",", ":")).replace(
	"<", "\\u003c"
)
figure = go.Figure()
figure.update_layout(
	xaxis={"title": "Relative Speed [%]", "range": [0, 110]},
	yaxis={"title": "Relative Torque [%]", "range": [0, 110]},
	margin={"l": 60, "r": 40, "t": 55, "b": 55},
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
	<title>Motor Measurements</title>
	<style>
		:root {{
			color-scheme: light;
			--ink: #20312e;
			--muted: #5c6c67;
			--line: #d7e0dc;
			--surface: #ffffff;
			--page: #f2f6f3;
			--accent: #087f68;
		}}
		* {{ box-sizing: border-box; }}
		body {{
			margin: 0;
			color: var(--ink);
			background: var(--page);
			font-family: "Segoe UI", sans-serif;
		}}
		main {{ max-width: 1200px; margin: 0 auto; padding: 2rem 1.25rem 3rem; }}
		header {{ border-bottom: 1px solid var(--line); margin-bottom: 1.5rem; }}
		h1 {{ margin: 0 0 1.25rem; font-family: Georgia, serif; font-size: 2rem; }}
		.selectors {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; margin-bottom: 0.75rem; }}
		.selector {{ display: grid; gap: 0.45rem; min-width: 0; }}
		label {{ color: var(--muted); font-size: 0.9rem; font-weight: 600; }}
		select {{
			width: 100%; min-height: 2.75rem; padding: 0.5rem 0.75rem;
			border: 1px solid #9eafa8; border-radius: 4px; background: var(--surface);
			color: var(--ink); font: inherit;
		}}
		select:focus-visible {{ outline: 3px solid #80c9b8; outline-offset: 2px; }}
		#plot-status {{ min-height: 1.5rem; color: var(--muted); font-size: 0.9rem; }}
		#measurement-plot {{ width: 100%; min-height: 480px; }}
		@media (max-width: 600px) {{
			main {{ padding: 1.25rem 0.75rem 2rem; }}
			h1 {{ font-size: 1.65rem; }}
			.selectors {{ grid-template-columns: 1fr; }}
			#measurement-plot {{ min-height: 380px; }}
		}}
	</style>
</head>
<body>
	<main>
		<header><h1>Motor Measurements</h1></header>
		<div class="selectors">
			<div class="selector">
				<label for="dataset">Dataset</label>
				<select id="dataset">{dataset_options}</select>
			</div>
			<div class="selector">
				<label for="measurement">Measurement</label>
				<select id="measurement">{measurement_options}</select>
			</div>
			<div class="selector">
				<label for="view">View</label>
				<select id="view"><option value="heatmap">Heatmap</option><option value="contour">2D Contour</option><option value="contour3d">3D Contour</option></select>
			</div>
		</div>
		<p id="plot-status" role="status" aria-live="polite"></p>
		{plot_html}
	</main>
	<script>
		const measurementData = {measurement_json};
		const allValues = Object.values(measurementData)
			.flatMap(dataset => Object.values(dataset).flat())
			.map(point => Number(point.value))
			.filter(Number.isFinite);
		const shared3DRange = [
			Math.min(0, ...allValues),
			Math.max(100, ...allValues),
		];
		const viewSelect = document.getElementById("view");
		const datasetSelect = document.getElementById("dataset");
		const measurementSelect = document.getElementById("measurement");
		const plotStatus = document.getElementById("plot-status");
		const plot = document.querySelector(".js-plotly-plot");
		const plotLayout = {{
			xaxis: {{ title: "Relative Speed [%]", range: [0, 110] }},
			yaxis: {{ title: "Relative Torque [%]", range: [0, 110] }},
			margin: {{ l: 60, r: 40, t: 55, b: 55 }},
			showlegend: false,
		}};

		function updateMeasurementPlot() {{
			const datasetName = datasetSelect.value;
			const measurement = measurementSelect.value;
			const is3D = viewSelect.value === "contour3d";
			const colorRange3D = measurement === "Motor losses" ? [0, 30] : shared3DRange;
			const points = (measurementData[datasetName] || {{}})[measurement] || [];
			const values = points.map(point => Number(point.value));
			const minimum = values.length ? Math.min(...values) : 0;
			const maximum = values.length ? Math.max(...values) : 100;
			const colorMinimum = minimum === maximum ? minimum - 1 : minimum;
			const colorMaximum = minimum === maximum ? maximum + 1 : maximum;
			const speeds = [...new Set(points.map(point => Number(point.F)))].sort((first, second) => first - second);
			const torques = [...new Set(points.map(point => Number(point.T)))].sort((first, second) => first - second);
			const contourAvailable = points.length >= 3 && speeds.length >= 2 && torques.length >= 2 && minimum !== maximum;
			const traces = [];
			if (viewSelect.value !== "heatmap" && contourAvailable) {{
				const valuesByPoint = new Map(points.map(point => [`${{Number(point.F)}}|${{Number(point.T)}}`, Number(point.value)]));
				const gridValues = torques.map(torque => speeds.map(speed => valuesByPoint.get(`${{speed}}|${{torque}}`) ?? null));
				const contourLevels = {{
					start: Math.floor(minimum / 2.5) * 2.5,
					end: Math.ceil(maximum / 2.5) * 2.5,
					size: 2.5,
				}};
				traces.push(is3D ? {{
					type: "surface",
					x: speeds,
					y: torques,
					z: gridValues,
					connectgaps: true,
					colorscale: "Viridis",
					cmin: colorRange3D[0],
					cmax: colorRange3D[1],
					opacity: 0.7,
					contours: {{ z: {{ ...contourLevels, show: true, color: "#20312e" }} }},
					showscale: false,
					hovertemplate: `Speed: %{{x}}%<br>Torque: %{{y}}%<br>Interpolated ${{measurement}}: %{{z:.2f}}%<extra></extra>`,
				}} : {{
					type: "contour",
					x: speeds,
					y: torques,
					z: gridValues,
					connectgaps: true,
					autocontour: false,
					contours: {{
						...contourLevels,
						coloring: "none",
						showlabels: true,
					}},
					line: {{ color: "#20312e", width: 1.5 }},
					showscale: false,
					hoverinfo: "skip",
				}});
			}}
			const trace = {{
				type: is3D ? "scatter3d" : "scatter",
				mode: "markers+text",
				x: points.map(point => Number(point.F)),
				y: points.map(point => Number(point.T)),
				...(is3D ? {{ z: values }} : {{}}),
				text: values.map(value => `${{value.toFixed(1)}}%`),
				textposition: "top center",
				marker: {{
					size: is3D ? 5 : 14,
					color: values,
					colorscale: "Viridis",
					cmin: is3D ? colorRange3D[0] : colorMinimum,
					cmax: is3D ? colorRange3D[1] : colorMaximum,
					showscale: true,
					colorbar: {{ title: `${{measurement}} [%]` }},
				}},
				customdata: values,
				hovertemplate: `Speed: %{{x}}%<br>Torque: %{{y}}%<br>${{measurement}}: %{{customdata:.2f}}%<extra></extra>`,
			}};
			plotStatus.textContent = points.length
				? `${{points.length}} operating points shown for ${{datasetName}}.`
				: `No ${{measurement}} values are available for ${{datasetName}}.`;
			if (viewSelect.value !== "heatmap" && points.length) {{
				plotStatus.textContent += contourAvailable
					? " Contours interpolate missing grid values."
					: " Not enough varying operating points to draw contours.";
			}}
			traces.push(trace);
			Plotly.react(plot, traces, {{
				...plotLayout,
				title: `${{datasetName}}: ${{measurement}}`,
				...(is3D ? {{ scene: {{
					xaxis: {{ title: "Relative Speed [%]", range: [0, 110] }},
					yaxis: {{ title: "Relative Torque [%]", range: [0, 110] }},
					zaxis: {{ title: `${{measurement}} [%]`, range: shared3DRange }},
				}} }} : {{}}),
			}}, {{ responsive: true }});
		}}

		viewSelect.addEventListener("change", updateMeasurementPlot);
		datasetSelect.addEventListener("change", updateMeasurementPlot);
		measurementSelect.addEventListener("change", updateMeasurementPlot);
		updateMeasurementPlot();
	</script>
</body>
</html>
"""

report_path = Path("Reports") / "cise_plot_measurements.html"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(report_html, encoding="utf-8")

print(f"Measurement plot report created: {report_path}")
webbrowser.open(report_path.resolve().as_uri())