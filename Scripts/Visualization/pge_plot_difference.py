import webbrowser
import json
from html import escape
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

FILENAME_DATA = "Data/motor_efficiency_import_data.xlsx"
DATASET_SHEETS = {
	"Induction Motor - Temp Stabilized": "IM Temp Stabilized",
	"Induction Motor - IEC 9-2": "IM IEC 9-2",
	"Induction Motor - NEMA PI": "IM NEMA PI",
	"Severe Induction Motor R1 - All Points": "IMSevere 10hp Rep 1 All",
	"Severe Induction Motor R1 - IEC Points": "IMSevere 10hp Rep 1 IEC 9-2",
	"Severe Induction Motor R1 - NEMA Points": "IMSevere 10hp Rep 1 NEMA PI",
	"Severe Induction Motor R2 - All Points": "IMSevere 10hp Rep 2 All",
	"Severe Induction Motor R2 - IEC Points": "IMSevere 10hp Rep 2 IEC 9-2",
	"Severe Induction Motor R2 - NEMA Points": "IMSevere 10hp Rep 2 NEMA PI",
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

dataframes = {
	name: pd.read_excel(FILENAME_DATA, sheet_name=sheet_name)
	for name, sheet_name in DATASET_SHEETS.items()
}

table_options = []
comparison_data = {}
measurement_options = "".join(
	f'<option value="{escape(measurement, quote=True)}">{escape(measurement)}</option>'
	for measurement in MEASUREMENTS
)

for name, dataframe in dataframes.items():
	table_options.append(
		f'<option value="{escape(name, quote=True)}">{escape(name)}</option>'
	)
	comparison_data[name] = {}
	for measurement in MEASUREMENTS:
		if measurement not in dataframe.columns or not {"F", "T"}.issubset(dataframe.columns):
			comparison_data[name][measurement] = []
			continue

		plot_data = dataframe.dropna(
			subset=["F", "T", measurement]
		)[["F", "T", measurement]].rename(
			columns={measurement: "value"}
		)
		comparison_data[name][measurement] = json.loads(
			plot_data.to_json(orient="records")
		)

comparison_json = json.dumps(comparison_data, separators=(",", ":")).replace(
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
	<title>Motor Measurement Difference</title>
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
		#comparison-status {{ min-height: 1.5rem; color: var(--muted); font-size: 0.9rem; }}
		#difference-plot {{ width: 100%; min-height: 480px; }}
		@media (max-width: 600px) {{
			main {{ padding: 1.25rem 0.75rem 2rem; }}
			h1 {{ font-size: 1.65rem; }}
			.selectors {{ grid-template-columns: 1fr; }}
			#difference-plot {{ min-height: 380px; }}
		}}
	</style>
</head>
<body>
	<main>
		<header><h1>Motor Measurement Difference</h1></header>
		<div class="selectors">
			<div class="selector">
				<label for="dataset-one">Dataset 1</label>
				<select id="dataset-one">{''.join(table_options)}</select>
			</div>
			<div class="selector">
				<label for="dataset-two">Dataset 2</label>
				<select id="dataset-two">{''.join(table_options)}</select>
			</div>
			<div class="selector">
				<label for="measurement">Measurement</label>
				<select id="measurement">{measurement_options}</select>
			</div>
		</div>
		<p id="comparison-status" role="status" aria-live="polite"></p>
		{plot_html}
	</main>
	<script>
		const measurementData = {comparison_json};
		const datasetOne = document.getElementById("dataset-one");
		const datasetTwo = document.getElementById("dataset-two");
		const measurementSelect = document.getElementById("measurement");
		const comparisonStatus = document.getElementById("comparison-status");
		const plot = document.querySelector(".js-plotly-plot");
		const plotLayout = {{
			xaxis: {{ title: "Relative Speed [%]", range: [0, 110] }},
			yaxis: {{ title: "Relative Torque [%]", range: [0, 110] }},
			margin: {{ l: 60, r: 40, t: 55, b: 55 }},
			showlegend: false,
		}};

		function updateDifferencePlot() {{
			const firstName = datasetOne.value;
			const secondName = datasetTwo.value;
			const measurement = measurementSelect.value;
			const firstData = measurementData[firstName][measurement] || [];
			const secondData = measurementData[secondName][measurement] || [];
			const firstByPoint = new Map(
				firstData.map(point => [
					`${{Number(point.F).toFixed(6)}}|${{Number(point.T).toFixed(6)}}`,
					point,
				])
			);
			const differences = secondData
				.flatMap(secondPoint => {{
					const key = `${{Number(secondPoint.F).toFixed(6)}}|${{Number(secondPoint.T).toFixed(6)}}`;
					const firstPoint = firstByPoint.get(key);
					return firstPoint ? [{{
						F: Number(firstPoint.F),
						T: Number(firstPoint.T),
						difference: Number(firstPoint.value) - Number(secondPoint.value),
					}}] : [];
				}});

			if (differences.length === 0) {{
				comparisonStatus.textContent = "No shared operating points are available for these selections.";
			}} else {{
				comparisonStatus.textContent = `${{differences.length}} shared operating point${{differences.length === 1 ? "" : "s"}}. Difference = Dataset 1 - Dataset 2 for ${{measurement}}.`;
			}}
			const limit = Math.max(
				1,
				...differences.map(point => Math.abs(point.difference))
			);
			const trace = {{
				type: "scatter",
				mode: "markers+text",
				x: differences.map(point => point.F),
				y: differences.map(point => point.T),
				text: differences.map(point => point.difference.toFixed(1)),
				textposition: "top center",
				marker: {{
					size: 13,
					color: differences.map(point => point.difference),
					colorscale: "RdYlGn",
					cmin: -limit,
					cmax: limit,
					colorbar: {{ title: "Difference [pp]" }},
				}},
				hovertemplate: `Speed: %{{x}}%<br>Torque: %{{y}}%<br>${{measurement}} difference: %{{marker.color:.2f}} pp<extra></extra>`,
			}};
			Plotly.react(plot, [trace], {{
				...plotLayout,
				title: `${{measurement}}: ${{firstName}} minus ${{secondName}}`,
			}}, {{ responsive: true }});
		}}

		datasetOne.addEventListener("change", updateDifferencePlot);
		datasetTwo.addEventListener("change", updateDifferencePlot);
		measurementSelect.addEventListener("change", updateDifferencePlot);
		datasetTwo.selectedIndex = Math.min(1, datasetTwo.options.length - 1);
		updateDifferencePlot();
	</script>
</body>
</html>
"""

report_path = Path("Reports") / "All Data" / "pge_plot_difference.html"
report_path.parent.mkdir(parents=True, exist_ok=True)
report_path.write_text(report_html, encoding="utf-8")

print(f"HTML efficiency difference report created: {report_path}")
webbrowser.open(report_path.resolve().as_uri())