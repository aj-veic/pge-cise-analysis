import os
import webbrowser
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# Sheet names
# ============================================================

# IEC standard with rotor temperature stabilization
SHEET_NAME_TEMP = "Stabilized temps run"

# IEC standard without rotor temperature stabilization
SHEET_NAME_NOTEMP = "IEC 9-2"

# NEMA Performance Index operating points
SHEET_NAME_NEMA = "PI"


# ============================================================
# Measurements to extract
# ============================================================

MEASUREMENT_EFFICIENCY_MOTOR = "MIO_Motor_Efficiency_prc"
MEASUREMENT_EFFICIENCY_DRIVE = "DI_Drive_Efficiency_prc"
MEASUREMENT_EFFICIENCY_SYSTEM = "SYS_System_Efficiency_prc"
MEASUREMENT_POWERFACTOR_MOTOR = "MIO_Power_Factor_prc"
MEASUREMENT_POWERFACTOR_DRIVE = "DI_Power_Factor_prc"

MEASUREMENT_DISPLAY_NAMES = {
    MEASUREMENT_EFFICIENCY_MOTOR: "Motor efficiency",
    MEASUREMENT_EFFICIENCY_DRIVE: "Drive efficiency",
    MEASUREMENT_EFFICIENCY_SYSTEM: "System efficiency",
    MEASUREMENT_POWERFACTOR_MOTOR: "Motor power factor",
    MEASUREMENT_POWERFACTOR_DRIVE: "Drive power factor",
}

# ============================================================
# Required operating points
# ============================================================

# IEC 61800-9-2 operating points found in IEC 9-2 tab of each spreadsheet
IEC_POINTS = pd.DataFrame({
    "F": [100, 90, 90, 50, 50, 50, 25, 25, 25],
    "T": [100, 100, 50, 100, 50, 25, 100, 50, 25]
})

# NEMA Performance Index operating points found in PI tab of each spreadsheet
NEMA_POINTS = pd.DataFrame({
    "F": [100, 90, 79, 60, 44],
    "T": [100, 100, 62, 36, 19]
})

# Temperature-stabilized reference operating points defined in the No Temp tab of each spreadsheet
TEMP_STABILIZED_POINTS = pd.DataFrame({
    "F": [100, 90, 90, 50, 50, 50, 25, 25, 25, 79, 60, 44],
    "T": [100, 100, 50, 100, 50, 25, 100, 50, 25, 62, 36, 19]
})

# MultiIndexes preserve the operating-point order when reindexing
IEC_POINT_INDEX = pd.MultiIndex.from_frame(IEC_POINTS)
NEMA_POINT_INDEX = pd.MultiIndex.from_frame(NEMA_POINTS)
TEMP_STABILIZED_POINT_INDEX = pd.MultiIndex.from_frame(TEMP_STABILIZED_POINTS)


# ============================================================
# Warning collection
# ============================================================

# Every warning generated during processing is stored here.
warnings_list = []


# ============================================================
# Function to extract a motor map
# ============================================================

def extract_motor_map(filename, sheet_name, measurements, include_all_points=False):
    output_columns = ["F", "T", *measurements.values()]
    coordinate_rows = {
        "Point_Relative_Rated_Freq_dec_prc": "F",
        "Point_Relative_Rated_Torque_dec_prc": "T",
    }
    row_names = {**coordinate_rows, **measurements}

    # --------------------------------------------------------
    # Check that the workbook exists
    # --------------------------------------------------------

    if not os.path.isfile(filename):
        warnings_list.append({
            "File": filename,
            "Sheet": sheet_name,
            "F": pd.NA,
            "T": pd.NA,
            "Issue": "File not found"
        })

        return pd.DataFrame(columns=output_columns)

    # --------------------------------------------------------
    # Read Excel and use Column B as the index
    # --------------------------------------------------------

    try:
        df = pd.read_excel(
            filename,
            sheet_name=sheet_name,
            index_col=None if include_all_points else 1,
            engine="openpyxl"
        )

        if include_all_points:
            index_name = df.columns[1]
            df = df.iloc[:, [1, *range(7, df.shape[1])]]
            df = df.set_index(index_name)

    except ValueError as error:
        warnings_list.append({
            "File": filename,
            "Sheet": sheet_name,
            "F": pd.NA,
            "T": pd.NA,
            "Issue": f"Worksheet could not be read: {error}"
        })

        return pd.DataFrame(columns=output_columns)

    except Exception as error:
        warnings_list.append({
            "File": filename,
            "Sheet": sheet_name,
            "F": pd.NA,
            "T": pd.NA,
            "Issue": f"Workbook read error: {error}"
        })

        return pd.DataFrame(columns=output_columns)

    # --------------------------------------------------------
    # Clean the row names
    # --------------------------------------------------------

    df.index = df.index.astype(str).str.strip()

    # --------------------------------------------------------
    # Confirm that every required row exists
    # --------------------------------------------------------

    missing_rows = [
        row_name
        for row_name in row_names
        if row_name not in df.index
    ]

    if missing_rows:
        for missing_row in missing_rows:
            warnings_list.append({
                "File": filename,
                "Sheet": sheet_name,
                "F": pd.NA,
                "T": pd.NA,
                "Issue": f"Missing required row: {missing_row}"
            })

        if any(row_name in coordinate_rows for row_name in missing_rows):
            return pd.DataFrame(columns=output_columns)

    # --------------------------------------------------------
    # Select rows, convert to numeric, and transpose
    # --------------------------------------------------------

    df = (
        df.reindex(list(row_names))
        .apply(pd.to_numeric, errors="coerce")
        .T
        .rename(columns=row_names)
        .dropna(subset=["F", "T"])
        .reset_index(drop=True)
    )

    # --------------------------------------------------------
    # Convert relative F and T values to percentages
    # --------------------------------------------------------

    df[["F", "T"]] = (
        df[["F", "T"]]
        .mul(100)
        .round()
        .astype(int)
    )

    # --------------------------------------------------------
    # Check for duplicate operating points
    # --------------------------------------------------------

    duplicate_mask = df.duplicated(
        subset=["F", "T"],
        keep=False
    )

    if duplicate_mask.any():

        duplicate_points = (
            df.loc[duplicate_mask, ["F", "T"]]
            .drop_duplicates()
        )

        for _, duplicate_row in duplicate_points.iterrows():
            warnings_list.append({
                "File": filename,
                "Sheet": sheet_name,
                "F": duplicate_row["F"],
                "T": duplicate_row["T"],
                "Issue": "Duplicate operating point"
            })

        # Keep the first value for each duplicate point so the
        # remaining data can still be processed.
        df = df.drop_duplicates(
            subset=["F", "T"],
            keep="first"
        )

    # --------------------------------------------------------
    # Keep the required points in the specified order
    # --------------------------------------------------------

    point_index = (
        NEMA_POINT_INDEX if sheet_name == SHEET_NAME_NEMA
        else TEMP_STABILIZED_POINT_INDEX if sheet_name == SHEET_NAME_TEMP
        else IEC_POINT_INDEX
    )
    df = (
        df.set_index(["F", "T"])
        .reindex(point_index)
        .reset_index()
    )

    # --------------------------------------------------------
    # Record missing points or measurement values
    # --------------------------------------------------------

    for measurement_name in measurements.values():
        missing_points = df.loc[
            df[measurement_name].isna(),
            ["F", "T"]
        ]

        for _, missing_row in missing_points.iterrows():
            warnings_list.append({
                "File": filename,
                "Sheet": sheet_name,
                "F": missing_row["F"],
                "T": missing_row["T"],
                "Issue": f"Missing operating point or value for {measurement_name}"
            })

    return df


# ============================================================
# Induction motor
# ============================================================

FILENAME_IM = (
    "Data/IM_Dry Run Stabilized Temps vs IEC 9-2 vs PI.xlsx"
)

df_im_temp_n_motor = extract_motor_map(
    FILENAME_IM,
    SHEET_NAME_TEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nInduction Motor temperature-stabilized reference dataframe:")
print(df_im_temp_n_motor)


df_im_notemp_n_motor = extract_motor_map(
    FILENAME_IM,
    SHEET_NAME_NOTEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nInduction Motor IEC 9-2 dataframe:")
print(df_im_notemp_n_motor)


df_im_nema_n_motor = extract_motor_map(
    FILENAME_IM,
    SHEET_NAME_NEMA,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

print("\nInduction Motor NEMA PI dataframe:")
print(df_im_nema_n_motor)


# ============================================================
# Synchronous reluctance motor
# ============================================================

FILENAME_SYNRM = (
    "Data/Jan2025_SynRM_Dry Run Stabilized Temps vs IEC 9-2 vs PI.xlsx"
)

df_synrm_temp_n_motor = extract_motor_map(
    FILENAME_SYNRM,
    SHEET_NAME_TEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSynRM temperature-stabilized reference dataframe:")
print(df_synrm_temp_n_motor)


df_synrm_notemp_n_motor = extract_motor_map(
    FILENAME_SYNRM,
    SHEET_NAME_NOTEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSynRM IEC 9-2 dataframe:")
print(df_synrm_notemp_n_motor)


df_synrm_nema_n_motor = extract_motor_map(
    FILENAME_SYNRM,
    SHEET_NAME_NEMA,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

print("\nSynRM NEMA PI dataframe:")
print(df_synrm_nema_n_motor)


# ============================================================
# PM-assisted synchronous reluctance motor
# ============================================================

# Replace this path if PMASynRM has a different workbook.
FILENAME_PMASYNRM = (
    "Data/PMa-SynRM_Dry Run Stabilized Temps vs IEC 9-2 vs PI.xlsx"
)

df_pmasynrm_temp_n_motor = extract_motor_map(
    FILENAME_PMASYNRM,
    SHEET_NAME_TEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nPMASynRM temperature-stabilized reference dataframe:")
print(df_pmasynrm_temp_n_motor)


df_pmasynrm_notemp_n_motor = extract_motor_map(
    FILENAME_PMASYNRM,
    SHEET_NAME_NOTEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nPMASynRM IEC 9-2 dataframe:")
print(df_pmasynrm_notemp_n_motor)


df_pmasynrm_nema_n_motor = extract_motor_map(
    FILENAME_PMASYNRM,
    SHEET_NAME_NEMA,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

print("\nPMASynRM NEMA PI dataframe:")
print(df_pmasynrm_nema_n_motor)


# ============================================================
# Synchronous permanent-magnet motor
# ============================================================

FILENAME_SMPMSM = (
    "Data/SMPMSM_Dry Run Stabilized Temps vs IEC 9-2 vs PI points.xlsx"
)

df_smpmsm_temp_n_motor = extract_motor_map(
    FILENAME_SMPMSM,
    SHEET_NAME_TEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSMPMSM temperature-stabilized reference dataframe:")
print(df_smpmsm_temp_n_motor)


df_smpmsm_notemp_n_motor = extract_motor_map(
    FILENAME_SMPMSM,
    SHEET_NAME_NOTEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSMPMSM IEC 9-2 dataframe:")
print(df_smpmsm_notemp_n_motor)


df_smpmsm_nema_n_motor = extract_motor_map(
    FILENAME_SMPMSM,
    SHEET_NAME_NEMA,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

print("\nSMPMSM NEMA PI dataframe:")
print(df_smpmsm_nema_n_motor)


# ============================================================
# Switched reluctance motor
# ============================================================

FILENAME_SRM = (
    "Data/SRM_Dry Run Stabilized Temps vs IEC 9-2 vs PI.xlsx"
)

df_srm_temp_n_motor = extract_motor_map(
    FILENAME_SRM,
    SHEET_NAME_TEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSRM temperature-stabilized reference dataframe:")
print(df_srm_temp_n_motor)


df_srm_notemp_n_motor = extract_motor_map(
    FILENAME_SRM,
    SHEET_NAME_NOTEMP,
    MEASUREMENT_DISPLAY_NAMES
)

print("\nSRM IEC 9-2 dataframe:")
print(df_srm_notemp_n_motor)


df_srm_nema_n_motor = extract_motor_map(
    FILENAME_SRM,
    SHEET_NAME_NEMA,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

print("\nSRM NEMA PI dataframe:")
print(df_srm_nema_n_motor)


# ============================================================
# Create and display the complete warning table
# ============================================================

WARNING_COLUMNS = [
    "File",
    "Sheet",
    "F",
    "T",
    "Issue"
]

df_warnings = pd.DataFrame(
    warnings_list,
    columns=WARNING_COLUMNS
)

print("\n")
print("=" * 100)
print("WARNINGS SUMMARY")
print("=" * 100)

if df_warnings.empty:
    print("No warnings found.")

else:
    df_warnings = (
        df_warnings
        .drop_duplicates()
        .sort_values(
            by=["File", "Sheet", "Issue", "F", "T"],
            na_position="last"
        )
        .reset_index(drop=True)
    )

    # Display every row and prevent long text from being truncated
    with pd.option_context(
        "display.max_rows", None,
        "display.max_columns", None,
        "display.max_colwidth", None,
        "display.width", None
    ):
        print(df_warnings.to_string(index=False))

    print("\nWarning counts by issue:")
    print(
        df_warnings["Issue"]
        .value_counts()
        .to_string()
    )

    print("\nWarning counts by workbook and sheet:")
    print(
        df_warnings
        .groupby(["File", "Sheet"])
        .size()
        .rename("Warning Count")
        .to_string()
    )

# ...existing code...

# ============================================================
# Create an HTML report containing all tables
# ============================================================

report_tables = {
    "Induction Motor — temperature-stabilized reference": df_im_temp_n_motor,
    "Induction Motor — IEC 9-2": df_im_notemp_n_motor,
    "Induction Motor — NEMA PI": df_im_nema_n_motor,
    "SynRM — temperature-stabilized reference": df_synrm_temp_n_motor,
    "SynRM — IEC 9-2": df_synrm_notemp_n_motor,
    "SynRM — NEMA PI": df_synrm_nema_n_motor,
    "PMASynRM — temperature-stabilized reference": df_pmasynrm_temp_n_motor,
    "PMASynRM — IEC 9-2": df_pmasynrm_notemp_n_motor,
    "PMASynRM — NEMA PI": df_pmasynrm_nema_n_motor,
    "SMPMSM — temperature-stabilized reference": df_smpmsm_temp_n_motor,
    "SMPMSM — IEC 9-2": df_smpmsm_notemp_n_motor,
    "SMPMSM — NEMA PI": df_smpmsm_nema_n_motor,
    "SRM — temperature-stabilized reference": df_srm_temp_n_motor,
    "SRM — IEC 9-2": df_srm_notemp_n_motor,
    "SRM — NEMA PI": df_srm_nema_n_motor,
    "Warnings": df_warnings,
}

plot_tables = []

for table_title, dataframe in report_tables.items():
    if table_title == "Warnings":
        continue

    motor_type, dataset = table_title.split(" — ", maxsplit=1)

    for measurement_name in MEASUREMENT_DISPLAY_NAMES.values():
        measurement_table = (
            dataframe[["F", "T", measurement_name]]
            .rename(columns={measurement_name: "Value"})
        )
        measurement_table["Motor"] = motor_type
        measurement_table["Dataset"] = dataset
        measurement_table["Measurement"] = measurement_name
        plot_tables.append(
            measurement_table[
                ["Motor", "Dataset", "F", "T", "Measurement", "Value"]
            ]
        )

df_plot_data = pd.concat(plot_tables, ignore_index=True)
report_tables["Plot Data"] = df_plot_data

excel_motor_names = {
    "Induction Motor": "IM",
    "SynRM": "SynRM",
    "PMASynRM": "PMASynRM",
    "SMPMSM": "SMPMSM",
    "SRM": "SRM",
}
excel_table_names = {
    "temperature-stabilized reference": "Temp Stabilized",
    "IEC 9-2": "IEC 9-2",
    "NEMA PI": "NEMA PI",
}
excel_path = os.path.join("Data", "motor_efficiency_import_data_cise.xlsx")
os.makedirs(os.path.dirname(excel_path), exist_ok=True)

with pd.ExcelWriter(excel_path, engine="openpyxl") as excel_writer:
    for title, dataframe in report_tables.items():
        if title in {"Warnings", "Plot Data"}:
            sheet_name = title
        else:
            motor_name, table_name = title.split(" — ", maxsplit=1)
            sheet_name = (
                f"{excel_motor_names[motor_name]} "
                f"{excel_table_names[table_name]}"
            )

        dataframe.to_excel(
            excel_writer,
            sheet_name=sheet_name,
            index=False
        )

print(f"\nExcel data tables created: {excel_path}")

table_sections = []

for title, dataframe in report_tables.items():
    table_sections.append(
        f"<section><h2>{title}</h2>"
        f"{dataframe.to_html(index=False, border=0, classes='data-table', na_rep='—')}</section>"
    )

report_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Motor Efficiency Data Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 2rem; color: #222; }}
        section {{ margin: 2rem 0; overflow-x: auto; }}
        .data-table {{ border-collapse: collapse; }}
        .data-table th, .data-table td {{
            border: 1px solid #ccc; padding: 0.5rem 0.75rem; text-align: left;
        }}
        .data-table th {{ background: #f0f3f5; }}
        .data-table tr:nth-child(even) {{ background: #f8f9fa; }}
    </style>
</head>
<body>
    <h1>Motor Efficiency Data Report</h1>
    {''.join(table_sections)}
</body>
</html>
"""

report_path = os.path.join("Reports", "motor_efficiency_import_report.html")
os.makedirs(os.path.dirname(report_path), exist_ok=True)

with open(report_path, "w", encoding="utf-8") as report_file:
    report_file.write(report_html)

print(f"\nHTML report created: {report_path}")
webbrowser.open(Path(report_path).resolve().as_uri())

# ============================================================
# Optional warning export
# ============================================================

# Uncomment these lines to export the warning table.

# OUTPUT_WARNINGS = "Data/motor_data_warnings.xlsx"
#
# df_warnings.to_excel(
#     OUTPUT_WARNINGS,
#     index=False,
#     engine="openpyxl"
# )
#
# print(f"\nWarnings exported to: {OUTPUT_WARNINGS}")