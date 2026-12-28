import os
import json
import webbrowser
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ============================================================
# Sheet name
# ============================================================

SHEET_NAME = "Importer (Not For Lab Use)"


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

# IEC 61800-9-2 operating points
IEC_POINTS = pd.DataFrame({
    "F": [100, 90, 90, 50, 50, 50, 25, 25, 25],
    "T": [100, 100, 50, 100, 50, 25, 100, 50, 25]
})

# NEMA Performance Index operating points
NEMA_POINTS = pd.DataFrame({
    "F": [100, 90, 79, 60, 44],
    "T": [100, 100, 62, 36, 19]
})

# All operating points in the AE importer sheet
ALL_POINTS = pd.DataFrame({
    "F": [50, 25, 90, 50, 25, 50, 25, 100, 90, 79, 60, 44, 100],
    "T": [100, 100, 50, 50, 50, 25, 25, 100, 100, 62, 36, 19, 50]
})

# MultiIndexes preserve the operating-point order when reindexing
IEC_POINT_INDEX = pd.MultiIndex.from_frame(IEC_POINTS)
NEMA_POINT_INDEX = pd.MultiIndex.from_frame(NEMA_POINTS)
ALL_POINT_INDEX = pd.MultiIndex.from_frame(ALL_POINTS)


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

    point_index = ALL_POINT_INDEX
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
# PMASynRM 20hp
# ============================================================

# Replicate 1
FILE_NAME_SYN_20HP_1 = (
    "Data/AE/AI4562AA_raw.xlsx"
)

df_pmasynrm_20_hp_1_all_points = extract_motor_map(
    FILE_NAME_SYN_20HP_1,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

df_pmasynrm_20_hp_1_iec_points = (
    df_pmasynrm_20_hp_1_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)

df_pmasynrm_20_hp_1_nema_points = (
    df_pmasynrm_20_hp_1_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



# Replicate 2
FILE_NAME_SYN_20HP_2 = (
    "Data/AE/AI4562BA_raw.xlsx"
)

df_pmasynrm_20_hp_2_all_points = extract_motor_map(
    FILE_NAME_SYN_20HP_2,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

df_pmasynrm_20_hp_2_iec_points = (
    df_pmasynrm_20_hp_2_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)

df_pmasynrm_20_hp_2_nema_points = (
    df_pmasynrm_20_hp_2_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



# Replicate 3
FILE_NAME_SYN_20HP_3 = (
    "Data/AE/AI4562EA_raw.xlsx"
)

df_pmasynrm_20_hp_3_all_points = extract_motor_map(
    FILE_NAME_SYN_20HP_3,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

df_pmasynrm_20_hp_3_iec_points = (
    df_pmasynrm_20_hp_3_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)

df_pmasynrm_20_hp_3_nema_points = (
    df_pmasynrm_20_hp_3_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



# Replicate 4
FILE_NAME_SYN_20HP_4 = (
    "Data/AE/AI4562FA_raw.xlsx"
)

df_pmasynrm_20_hp_4_all_points = extract_motor_map(
    FILE_NAME_SYN_20HP_4,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True
)

df_pmasynrm_20_hp_4_iec_points = (
    df_pmasynrm_20_hp_4_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)

df_pmasynrm_20_hp_4_nema_points = (
    df_pmasynrm_20_hp_4_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



# ============================================================
# PMASynRM 10hp
# ============================================================

FILE_NAME_PMASYNRM_10_HP_1 = "Data/AE/AG4561AA_raw.xlsx"
df_pmasynrm_10_hp_oem_1_all_points = extract_motor_map(
    FILE_NAME_PMASYNRM_10_HP_1,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_pmasynrm_10_hp_oem_1_iec_points = (
    df_pmasynrm_10_hp_oem_1_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_pmasynrm_10_hp_oem_1_nema_points = (
    df_pmasynrm_10_hp_oem_1_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)

FILE_NAME_PMASYNRM_10_HP_2 = "Data/AE/AG4561BA_raw.xlsx"
df_pmasynrm_10_hp_oem_2_all_points = extract_motor_map(
    FILE_NAME_PMASYNRM_10_HP_2,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_pmasynrm_10_hp_oem_2_iec_points = (
    df_pmasynrm_10_hp_oem_2_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_pmasynrm_10_hp_oem_2_nema_points = (
    df_pmasynrm_10_hp_oem_2_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)

FILE_NAME_PMASYNRM_10_HP_3 = "Data/AE/AG4561CA_raw.xlsx"
df_pmasynrm_10_hp_nonoem_1_all_points = extract_motor_map(
    FILE_NAME_PMASYNRM_10_HP_3,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_pmasynrm_10_hp_nonoem_1_iec_points = (
    df_pmasynrm_10_hp_nonoem_1_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_pmasynrm_10_hp_nonoem_1_nema_points = (
    df_pmasynrm_10_hp_nonoem_1_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)

FILE_NAME_PMASYNRM_10_HP_4 = "Data/AE/AG4561DA_raw.xlsx"
df_pmasynrm_10_hp_nonoem_2_all_points = extract_motor_map(
    FILE_NAME_PMASYNRM_10_HP_4,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_pmasynrm_10_hp_nonoem_2_iec_points = (
    df_pmasynrm_10_hp_nonoem_2_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_pmasynrm_10_hp_nonoem_2_nema_points = (
    df_pmasynrm_10_hp_nonoem_2_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



# ============================================================
# IMSevere 10hp
# ============================================================

FILE_NAME_IM_SEVERE_10_HP_1 = "Data/AE/AG4405AA_raw.xlsx"
df_im_severe_10_hp_1_all_points = extract_motor_map(
    FILE_NAME_IM_SEVERE_10_HP_1,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_im_severe_10_hp_1_iec_points = (
    df_im_severe_10_hp_1_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_im_severe_10_hp_1_nema_points = (
    df_im_severe_10_hp_1_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)

FILE_NAME_IM_SEVERE_10_HP_2 = "Data/AE/AG4405BA_raw.xlsx"
df_im_severe_10_hp_2_all_points = extract_motor_map(
    FILE_NAME_IM_SEVERE_10_HP_2,
    SHEET_NAME,
    MEASUREMENT_DISPLAY_NAMES,
    include_all_points=True,
)
df_im_severe_10_hp_2_iec_points = (
    df_im_severe_10_hp_2_all_points
    .set_index(["F", "T"])
    .reindex(IEC_POINT_INDEX)
    .reset_index()
)
df_im_severe_10_hp_2_nema_points = (
    df_im_severe_10_hp_2_all_points
    .set_index(["F", "T"])
    .reindex(NEMA_POINT_INDEX)
    .reset_index()
)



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

motor_efficiency_summary = ALL_POINTS.copy()
motor_efficiency_summary["F"] = motor_efficiency_summary["F"].astype(int)
motor_efficiency_summary["T"] = motor_efficiency_summary["T"].astype(int)

replicate_efficiency_tables = {
    "OEM 1": df_pmasynrm_20_hp_1_all_points,
    "OEM 2": df_pmasynrm_20_hp_2_all_points,
    "NonOEM 1": df_pmasynrm_20_hp_3_all_points,
    "NonOEM 2": df_pmasynrm_20_hp_4_all_points,
}

for replicate_name, dataframe in replicate_efficiency_tables.items():
    replicate_values = (
        dataframe.set_index(["F", "T"])["Motor efficiency"]
        .rename(replicate_name)
    )
    motor_efficiency_summary = motor_efficiency_summary.merge(
        replicate_values.reset_index(),
        on=["F", "T"],
        how="left"
    )

motor_efficiency_columns = list(replicate_efficiency_tables)
summary_values = motor_efficiency_summary[motor_efficiency_columns].apply(
    pd.to_numeric,
    errors="coerce"
)
motor_efficiency_summary["Mean"] = summary_values.mean(axis=1)
motor_efficiency_summary["Minimum"] = summary_values.min(axis=1)
motor_efficiency_summary["Maximum"] = summary_values.max(axis=1)
motor_efficiency_summary["Range"] = (
    motor_efficiency_summary["Maximum"] - motor_efficiency_summary["Minimum"]
)
motor_efficiency_summary["Std Dev"] = summary_values.std(axis=1)
motor_efficiency_summary = motor_efficiency_summary.round(2)

motor_efficiency_summary_10hp = ALL_POINTS.copy()
motor_efficiency_summary_10hp["F"] = motor_efficiency_summary_10hp["F"].astype(int)
motor_efficiency_summary_10hp["T"] = motor_efficiency_summary_10hp["T"].astype(int)

replicate_efficiency_tables_10hp = {
    "OEM 1": df_pmasynrm_10_hp_oem_1_all_points,
    "OEM 2": df_pmasynrm_10_hp_oem_2_all_points,
    "NonOEM 1": df_pmasynrm_10_hp_nonoem_1_all_points,
    "NonOEM 2": df_pmasynrm_10_hp_nonoem_2_all_points,
}

for replicate_name, dataframe in replicate_efficiency_tables_10hp.items():
    replicate_values = (
        dataframe.set_index(["F", "T"])["Motor efficiency"]
        .rename(replicate_name)
    )
    motor_efficiency_summary_10hp = motor_efficiency_summary_10hp.merge(
        replicate_values.reset_index(),
        on=["F", "T"],
        how="left"
    )

motor_efficiency_columns_10hp = list(replicate_efficiency_tables_10hp)
summary_values_10hp = motor_efficiency_summary_10hp[motor_efficiency_columns_10hp].apply(
    pd.to_numeric,
    errors="coerce"
)
motor_efficiency_summary_10hp["Mean"] = summary_values_10hp.mean(axis=1)
motor_efficiency_summary_10hp["Minimum"] = summary_values_10hp.min(axis=1)
motor_efficiency_summary_10hp["Maximum"] = summary_values_10hp.max(axis=1)
motor_efficiency_summary_10hp["Range"] = (
    motor_efficiency_summary_10hp["Maximum"]
    - motor_efficiency_summary_10hp["Minimum"]
)
motor_efficiency_summary_10hp["Std Dev"] = summary_values_10hp.std(axis=1)
motor_efficiency_summary_10hp = motor_efficiency_summary_10hp.round(2)

motor_efficiency_summary_im_severe_10hp = ALL_POINTS.copy()
motor_efficiency_summary_im_severe_10hp["F"] = motor_efficiency_summary_im_severe_10hp["F"].astype(int)
motor_efficiency_summary_im_severe_10hp["T"] = motor_efficiency_summary_im_severe_10hp["T"].astype(int)

replicate_efficiency_tables_im_severe_10hp = {
    "Replicate 1": df_im_severe_10_hp_1_all_points,
    "Replicate 2": df_im_severe_10_hp_2_all_points,
}

for replicate_name, dataframe in replicate_efficiency_tables_im_severe_10hp.items():
    replicate_values = (
        dataframe.set_index(["F", "T"])["Motor efficiency"]
        .rename(replicate_name)
    )
    motor_efficiency_summary_im_severe_10hp = motor_efficiency_summary_im_severe_10hp.merge(
        replicate_values.reset_index(),
        on=["F", "T"],
        how="left"
    )

motor_efficiency_columns_im_severe_10hp = list(replicate_efficiency_tables_im_severe_10hp)
summary_values_im_severe_10hp = motor_efficiency_summary_im_severe_10hp[motor_efficiency_columns_im_severe_10hp].apply(
    pd.to_numeric,
    errors="coerce"
)
motor_efficiency_summary_im_severe_10hp["Mean"] = summary_values_im_severe_10hp.mean(axis=1)
motor_efficiency_summary_im_severe_10hp["Minimum"] = summary_values_im_severe_10hp.min(axis=1)
motor_efficiency_summary_im_severe_10hp["Maximum"] = summary_values_im_severe_10hp.max(axis=1)
motor_efficiency_summary_im_severe_10hp["Range"] = (
    motor_efficiency_summary_im_severe_10hp["Maximum"]
    - motor_efficiency_summary_im_severe_10hp["Minimum"]
)
motor_efficiency_summary_im_severe_10hp["Std Dev"] = summary_values_im_severe_10hp.std(axis=1)
motor_efficiency_summary_im_severe_10hp = motor_efficiency_summary_im_severe_10hp.round(2)

report_tables = {
    "PMASynRM 20hp Motor Efficiency by Operating Point and Replicate": motor_efficiency_summary,
    "PMASynRM 10hp Motor Efficiency by Operating Point and Replicate": motor_efficiency_summary_10hp,
    "IMSevere 10hp Motor Efficiency by Operating Point and Replicate": motor_efficiency_summary_im_severe_10hp,
    "PMASynRM — OEM 1 all points": df_pmasynrm_20_hp_1_all_points,
    "PMASynRM — OEM 1 IEC points": df_pmasynrm_20_hp_1_iec_points,
    "PMASynRM — OEM 1 NEMA points": df_pmasynrm_20_hp_1_nema_points,
    "PMASynRM — OEM 2 all points": df_pmasynrm_20_hp_2_all_points,
    "PMASynRM — OEM 2 IEC points": df_pmasynrm_20_hp_2_iec_points,
    "PMASynRM — OEM 2 NEMA points": df_pmasynrm_20_hp_2_nema_points,
    "PMASynRM — NonOEM 1 all points": df_pmasynrm_20_hp_3_all_points,
    "PMASynRM — NonOEM 1 IEC points": df_pmasynrm_20_hp_3_iec_points,
    "PMASynRM — NonOEM 1 NEMA points": df_pmasynrm_20_hp_3_nema_points,
    "PMASynRM — NonOEM 2 all points": df_pmasynrm_20_hp_4_all_points,
    "PMASynRM — NonOEM 2 IEC points": df_pmasynrm_20_hp_4_iec_points,
    "PMASynRM — NonOEM 2 NEMA points": df_pmasynrm_20_hp_4_nema_points,
    "PMASynRM 10hp — OEM 1 all points": df_pmasynrm_10_hp_oem_1_all_points,
    "PMASynRM 10hp — OEM 1 IEC points": df_pmasynrm_10_hp_oem_1_iec_points,
    "PMASynRM 10hp — OEM 1 NEMA points": df_pmasynrm_10_hp_oem_1_nema_points,
    "PMASynRM 10hp — OEM 2 all points": df_pmasynrm_10_hp_oem_2_all_points,
    "PMASynRM 10hp — OEM 2 IEC points": df_pmasynrm_10_hp_oem_2_iec_points,
    "PMASynRM 10hp — OEM 2 NEMA points": df_pmasynrm_10_hp_oem_2_nema_points,
    "PMASynRM 10hp — NonOEM 1 all points": df_pmasynrm_10_hp_nonoem_1_all_points,
    "PMASynRM 10hp — NonOEM 1 IEC points": df_pmasynrm_10_hp_nonoem_1_iec_points,
    "PMASynRM 10hp — NonOEM 1 NEMA points": df_pmasynrm_10_hp_nonoem_1_nema_points,
    "PMASynRM 10hp — NonOEM 2 all points": df_pmasynrm_10_hp_nonoem_2_all_points,
    "PMASynRM 10hp — NonOEM 2 IEC points": df_pmasynrm_10_hp_nonoem_2_iec_points,
    "PMASynRM 10hp — NonOEM 2 NEMA points": df_pmasynrm_10_hp_nonoem_2_nema_points,
    "IMSevere 10hp — Replicate 1 all points": df_im_severe_10_hp_1_all_points,
    "IMSevere 10hp — Replicate 1 IEC points": df_im_severe_10_hp_1_iec_points,
    "IMSevere 10hp — Replicate 1 NEMA points": df_im_severe_10_hp_1_nema_points,
    "IMSevere 10hp — Replicate 2 all points": df_im_severe_10_hp_2_all_points,
    "IMSevere 10hp — Replicate 2 IEC points": df_im_severe_10_hp_2_iec_points,
    "IMSevere 10hp — Replicate 2 NEMA points": df_im_severe_10_hp_2_nema_points,
    "Warnings": df_warnings,
}

plot_tables = []

for table_title, dataframe in report_tables.items():
    if table_title in {
        "Warnings",
        "Plot Data",
        "PMASynRM 20hp Motor Efficiency by Operating Point and Replicate",
        "PMASynRM 10hp Motor Efficiency by Operating Point and Replicate",
        "IMSevere 10hp Motor Efficiency by Operating Point and Replicate",
    }:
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
    "PMASynRM": "PMASynRM",
    "PMASynRM 10hp": "PMASynRM 10hp",
    "IMSevere 10hp": "IMSevere 10hp",
}
excel_table_names = {
    "OEM 1 all points": "OEM 1 All Points",
    "OEM 1 IEC points": "OEM 1 IEC Points",
    "OEM 1 NEMA points": "OEM 1 NEMA Points",
    "OEM 2 all points": "OEM 2 All Points",
    "OEM 2 IEC points": "OEM 2 IEC Points",
    "OEM 2 NEMA points": "OEM 2 NEMA Points",
    "NonOEM 1 all points": "NonOEM 1 All Points",
    "NonOEM 1 IEC points": "NonOEM 1 IEC Points",
    "NonOEM 1 NEMA points": "NonOEM 1 NEMA Points",
    "NonOEM 2 all points": "NonOEM 2 All Points",
    "NonOEM 2 IEC points": "NonOEM 2 IEC Points",
    "NonOEM 2 NEMA points": "NonOEM 2 NEMA Points",
    "Replicate 1 all points": "Replicate 1 All Points",
    "Replicate 1 IEC points": "Replicate 1 IEC Points",
    "Replicate 1 NEMA points": "Replicate 1 NEMA Points",
    "Replicate 2 all points": "Replicate 2 All Points",
    "Replicate 2 IEC points": "Replicate 2 IEC Points",
    "Replicate 2 NEMA points": "Replicate 2 NEMA Points",
    "replicate 1 all points": "Replicate 1 All Points",
    "replicate 1 IEC points": "Replicate 1 IEC Points",
    "replicate 1 NEMA points": "Replicate 1 NEMA Points",
    "replicate 2 all points": "Replicate 2 All Points",
    "replicate 2 IEC points": "Replicate 2 IEC Points",
    "replicate 2 NEMA points": "Replicate 2 NEMA Points",
    "replicate 3 all points": "Replicate 3 All Points",
    "replicate 3 IEC points": "Replicate 3 IEC Points",
    "replicate 3 NEMA points": "Replicate 3 NEMA Points",
    "replicate 4 all points": "Replicate 4 All Points",
    "replicate 4 IEC points": "Replicate 4 IEC Points",
    "replicate 4 NEMA points": "Replicate 4 NEMA Points",
}
excel_path = os.path.join("Data", "motor_efficiency_import_data_ae.xlsx")
os.makedirs(os.path.dirname(excel_path), exist_ok=True)

with pd.ExcelWriter(excel_path, engine="openpyxl") as excel_writer:
    for title, dataframe in report_tables.items():
        if title in {
            "Warnings",
            "Plot Data",
            "PMASynRM 20hp Motor Efficiency by Operating Point and Replicate",
            "PMASynRM 10hp Motor Efficiency by Operating Point and Replicate",
            "IMSevere 10hp Motor Efficiency by Operating Point and Replicate",
        }:
            if title == "PMASynRM 20hp Motor Efficiency by Operating Point and Replicate":
                sheet_name = "Motor Efficiency Summary 20hp"
            elif title == "PMASynRM 10hp Motor Efficiency by Operating Point and Replicate":
                sheet_name = "Motor Efficiency Summary 10hp"
            elif title == "IMSevere 10hp Motor Efficiency by Operating Point and Replicate":
                sheet_name = "Motor Efficiency Summary IMSevere 10hp"
            else:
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

operating_point_labels = [
    f"F {row.F:g}% | T {row.T:g}%"
    for row in motor_efficiency_summary.itertuples(index=False)
]

replicate_plot = go.Figure()
for replicate_name in motor_efficiency_columns:
    marker_symbol = "star" if replicate_name.startswith("OEM") else "circle"
    replicate_plot.add_trace(go.Scatter(
        x=pd.to_numeric(
            motor_efficiency_summary[replicate_name],
            errors="coerce"
        ),
        y=operating_point_labels,
        mode="markers",
        name=replicate_name,
        marker={"size": 9, "symbol": marker_symbol},
        customdata=motor_efficiency_summary[["F", "T"]].to_numpy(),
        hovertemplate=(
            "%{x:.2f}% efficiency"
            "<br>F: %{customdata[0]:g}%"
            "<br>T: %{customdata[1]:g}%"
            f"<br>{replicate_name}<extra></extra>"
        ),
    ))

replicate_plot.update_layout(
    title="PMASynRM 20hp Motor Efficiency by Operating Point and Replicate",
    xaxis={"title": "Motor Efficiency [%]", "range": [80, 100]},
    yaxis={
        "title": "Operating Point",
        "categoryorder": "array",
        "categoryarray": operating_point_labels,
    },
    height=max(650, 34 * len(operating_point_labels)),
    margin={"l": 180, "r": 40, "t": 70, "b": 100},
    legend={
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": -0.12,
        "yanchor": "top",
    },
)
replicate_plot_html = replicate_plot.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

operating_point_labels_10hp = [
    f"F {row.F:g}% | T {row.T:g}%"
    for row in motor_efficiency_summary_10hp.itertuples(index=False)
]

replicate_plot_10hp = go.Figure()
for replicate_name in motor_efficiency_columns_10hp:
    marker_symbol = "star" if replicate_name.startswith("OEM") else "circle"
    replicate_plot_10hp.add_trace(go.Scatter(
        x=pd.to_numeric(
            motor_efficiency_summary_10hp[replicate_name],
            errors="coerce"
        ),
        y=operating_point_labels_10hp,
        mode="markers",
        name=replicate_name,
        marker={"size": 9, "symbol": marker_symbol},
        customdata=motor_efficiency_summary_10hp[["F", "T"]].to_numpy(),
        hovertemplate=(
            "%{x:.2f}% efficiency"
            "<br>F: %{customdata[0]:g}%"
            "<br>T: %{customdata[1]:g}%"
            f"<br>{replicate_name}<extra></extra>"
        ),
    ))

replicate_plot_10hp.update_layout(
    title="PMASynRM 10hp Motor Efficiency by Operating Point and Replicate",
    xaxis={"title": "Motor Efficiency [%]", "range": [80, 100]},
    yaxis={
        "title": "Operating Point",
        "categoryorder": "array",
        "categoryarray": operating_point_labels_10hp,
    },
    height=max(650, 34 * len(operating_point_labels_10hp)),
    margin={"l": 180, "r": 40, "t": 70, "b": 100},
    legend={
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": -0.12,
        "yanchor": "top",
    },
)
replicate_plot_10hp_html = replicate_plot_10hp.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

operating_plot_20hp = go.Figure(go.Scatter(
    x=motor_efficiency_summary["F"],
    y=motor_efficiency_summary["T"],
    mode="markers",
    marker={
        "size": 14,
        "color": motor_efficiency_summary["Mean"],
        "colorscale": "Viridis",
        "cmin": motor_efficiency_summary["Mean"].min(),
        "cmax": motor_efficiency_summary["Mean"].max(),
        "showscale": True,
        "colorbar": {"title": "Mean Motor Efficiency [%]"},
    },
    customdata=motor_efficiency_summary[["Mean"]].to_numpy(),
    hovertemplate="Speed: %{x:.0f}%<br>Torque: %{y:.0f}%<br>Mean efficiency: %{customdata[0]:.2f}%<extra></extra>",
))
operating_plot_20hp.update_layout(
    title="PMASynRM 20hp Mean Motor Efficiency by Operating Point",
    xaxis={"title": "Relative Speed [%]", "range": [0, 110]},
    yaxis={"title": "Relative Torque [%]", "range": [0, 110]},
    height=560,
    margin={"l": 70, "r": 40, "t": 70, "b": 70},
)
operating_plot_20hp_html = operating_plot_20hp.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

operating_plot_10hp = go.Figure(go.Scatter(
    x=motor_efficiency_summary_10hp["F"],
    y=motor_efficiency_summary_10hp["T"],
    mode="markers",
    marker={
        "size": 14,
        "color": motor_efficiency_summary_10hp["Mean"],
        "colorscale": "Viridis",
        "cmin": motor_efficiency_summary_10hp["Mean"].min(),
        "cmax": motor_efficiency_summary_10hp["Mean"].max(),
        "showscale": True,
        "colorbar": {"title": "Mean Motor Efficiency [%]"},
    },
    customdata=motor_efficiency_summary_10hp[["Mean"]].to_numpy(),
    hovertemplate="Speed: %{x:.0f}%<br>Torque: %{y:.0f}%<br>Mean efficiency: %{customdata[0]:.2f}%<extra></extra>",
))
operating_plot_10hp.update_layout(
    title="PMASynRM 10hp Mean Motor Efficiency by Operating Point",
    xaxis={"title": "Relative Speed [%]", "range": [0, 110]},
    yaxis={"title": "Relative Torque [%]", "range": [0, 110]},
    height=560,
    margin={"l": 70, "r": 40, "t": 70, "b": 70},
)
operating_plot_10hp_html = operating_plot_10hp.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

point_sets_20hp = {
    "all": motor_efficiency_summary,
    "iec": motor_efficiency_summary.set_index(["F", "T"]).reindex(IEC_POINT_INDEX).reset_index(),
    "nema": motor_efficiency_summary.set_index(["F", "T"]).reindex(NEMA_POINT_INDEX).reset_index(),
}
point_sets_10hp = {
    "all": motor_efficiency_summary_10hp,
    "iec": motor_efficiency_summary_10hp.set_index(["F", "T"]).reindex(IEC_POINT_INDEX).reset_index(),
    "nema": motor_efficiency_summary_10hp.set_index(["F", "T"]).reindex(NEMA_POINT_INDEX).reset_index(),
}
summary_columns_20hp = [
    "F", "T", *motor_efficiency_columns,
    "Mean", "Minimum", "Maximum", "Range", "Std Dev",
]
summary_columns_10hp = [
    "F", "T", *motor_efficiency_columns_10hp,
    "Mean", "Minimum", "Maximum", "Range", "Std Dev",
]

replicate_plot_html = f"""
<div class="point-filter">
    <label for="points-20hp">Operating points</label>
    <select id="points-20hp">
        <option value="all">All</option>
        <option value="iec">IEC</option>
        <option value="nema">NEMA</option>
    </select>
</div>
{replicate_plot_html}
<script>
    (() => {{
        const pointSets = {json.dumps({
            mode: json.loads(data) for mode, data in {
                mode: dataframe[summary_columns_20hp].to_json(orient="records")
                for mode, dataframe in point_sets_20hp.items()
            }.items()
        })};
        const replicateNames = {json.dumps(motor_efficiency_columns)};
        const select = document.getElementById("points-20hp");

        function updatePoints() {{
            const rows = pointSets[select.value] || [];
            const labels = rows.map(row => `F ${{row.F}}% | T ${{row.T}}%`);
            const plot = document.querySelector("#plot-20hp .js-plotly-plot");
            if (!plot) return;
            const xValues = replicateNames.map(name => rows.map(row => Number(row[name])));
            const yValues = replicateNames.map(() => labels);
            const customValues = replicateNames.map(() => rows.map(row => [Number(row.F), Number(row.T)]));
            Plotly.restyle(plot, {{
                x: xValues,
                y: yValues,
                customdata: customValues,
            }}, replicateNames.map((_, index) => index));
            Plotly.relayout(plot, {{
                "yaxis.categoryarray": labels,
                "yaxis.categoryorder": "array",
            }});
            updateSummaryTable("summary-20hp-table", rows);
            const operatingPlot = document.querySelector("#operating-plot-20hp .js-plotly-plot");
            if (operatingPlot) {{
                Plotly.restyle(operatingPlot, {{
                    x: [rows.map(row => Number(row.F))],
                    y: [rows.map(row => Number(row.T))],
                    customdata: [rows.map(row => [Number(row.Mean)])],
                    marker: {{
                        size: 14,
                        color: rows.map(row => Number(row.Mean)),
                        cmin: Math.min(...rows.map(row => Number(row.Mean))),
                        cmax: Math.max(...rows.map(row => Number(row.Mean))),
                        colorscale: "Viridis",
                        showscale: true,
                        colorbar: {{ title: "Mean Motor Efficiency [%]" }},
                    }},
                }}, [0]);
            }}
        }}

        select.addEventListener("change", updatePoints);
    }})();
</script>
"""

replicate_plot_10hp_html = f"""
<div class="point-filter">
    <label for="points-10hp">Operating points</label>
    <select id="points-10hp">
        <option value="all">All</option>
        <option value="iec">IEC</option>
        <option value="nema">NEMA</option>
    </select>
</div>
{replicate_plot_10hp_html}
<script>
    (() => {{
        const pointSets = {json.dumps({
            mode: json.loads(data) for mode, data in {
                mode: dataframe[summary_columns_10hp].to_json(orient="records")
                for mode, dataframe in point_sets_10hp.items()
            }.items()
        })};
        const replicateNames = {json.dumps(motor_efficiency_columns_10hp)};
        const select = document.getElementById("points-10hp");

        function updatePoints() {{
            const rows = pointSets[select.value] || [];
            const labels = rows.map(row => `F ${{row.F}}% | T ${{row.T}}%`);
            const plot = document.querySelector("#plot-10hp .js-plotly-plot");
            if (!plot) return;
            const xValues = replicateNames.map(name => rows.map(row => Number(row[name])));
            const yValues = replicateNames.map(() => labels);
            const customValues = replicateNames.map(() => rows.map(row => [Number(row.F), Number(row.T)]));
            Plotly.restyle(plot, {{
                x: xValues,
                y: yValues,
                customdata: customValues,
            }}, replicateNames.map((_, index) => index));
            Plotly.relayout(plot, {{
                "yaxis.categoryarray": labels,
                "yaxis.categoryorder": "array",
            }});
            updateSummaryTable("summary-10hp-table", rows);
            const operatingPlot = document.querySelector("#operating-plot-10hp .js-plotly-plot");
            if (operatingPlot) {{
                Plotly.restyle(operatingPlot, {{
                    x: [rows.map(row => Number(row.F))],
                    y: [rows.map(row => Number(row.T))],
                    customdata: [rows.map(row => [Number(row.Mean)])],
                    marker: {{
                        size: 14,
                        color: rows.map(row => Number(row.Mean)),
                        cmin: Math.min(...rows.map(row => Number(row.Mean))),
                        cmax: Math.max(...rows.map(row => Number(row.Mean))),
                        colorscale: "Viridis",
                        showscale: true,
                        colorbar: {{ title: "Mean Motor Efficiency [%]" }},
                    }},
                }}, [0]);
            }}
        }}

        select.addEventListener("change", updatePoints);
    }})();
</script>
"""

operating_point_labels_im_severe_10hp = [
    f"F {row.F:g}% | T {row.T:g}%"
    for row in motor_efficiency_summary_im_severe_10hp.itertuples(index=False)
]

replicate_plot_im_severe_10hp = go.Figure()
for replicate_name in motor_efficiency_columns_im_severe_10hp:
    replicate_plot_im_severe_10hp.add_trace(go.Scatter(
        x=pd.to_numeric(
            motor_efficiency_summary_im_severe_10hp[replicate_name],
            errors="coerce"
        ),
        y=operating_point_labels_im_severe_10hp,
        mode="markers",
        name=replicate_name,
        marker={"size": 9, "symbol": "circle"},
        customdata=motor_efficiency_summary_im_severe_10hp[["F", "T"]].to_numpy(),
        hovertemplate=(
            "%{x:.2f}% efficiency"
            "<br>F: %{customdata[0]:g}%"
            "<br>T: %{customdata[1]:g}%"
            f"<br>{replicate_name}<extra></extra>"
        ),
    ))

replicate_plot_im_severe_10hp.update_layout(
    title="IMSevere 10hp Motor Efficiency by Operating Point and Replicate",
    xaxis={"title": "Motor Efficiency [%]", "range": [80, 100]},
    yaxis={
        "title": "Operating Point",
        "categoryorder": "array",
        "categoryarray": operating_point_labels_im_severe_10hp,
    },
    height=max(650, 34 * len(operating_point_labels_im_severe_10hp)),
    margin={"l": 180, "r": 40, "t": 70, "b": 100},
    legend={
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": -0.12,
        "yanchor": "top",
    },
)
replicate_plot_im_severe_10hp_html = replicate_plot_im_severe_10hp.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

operating_plot_im_severe_10hp = go.Figure(go.Scatter(
    x=motor_efficiency_summary_im_severe_10hp["F"],
    y=motor_efficiency_summary_im_severe_10hp["T"],
    mode="markers",
    marker={
        "size": 14,
        "color": motor_efficiency_summary_im_severe_10hp["Mean"],
        "colorscale": "Viridis",
        "cmin": motor_efficiency_summary_im_severe_10hp["Mean"].min(),
        "cmax": motor_efficiency_summary_im_severe_10hp["Mean"].max(),
        "showscale": True,
        "colorbar": {"title": "Mean Motor Efficiency [%]"},
    },
    customdata=motor_efficiency_summary_im_severe_10hp[["Mean"]].to_numpy(),
    hovertemplate="Speed: %{x:.0f}%<br>Torque: %{y:.0f}%<br>Mean efficiency: %{customdata[0]:.2f}%<extra></extra>",
))
operating_plot_im_severe_10hp.update_layout(
    title="IMSevere 10hp Mean Motor Efficiency by Operating Point",
    xaxis={"title": "Relative Speed [%]", "range": [0, 110]},
    yaxis={"title": "Relative Torque [%]", "range": [0, 110]},
    height=560,
    margin={"l": 70, "r": 40, "t": 70, "b": 70},
)
operating_plot_im_severe_10hp_html = operating_plot_im_severe_10hp.to_html(
    full_html=False,
    include_plotlyjs="cdn",
    config={"responsive": True},
)

point_sets_im_severe_10hp = {
    "all": motor_efficiency_summary_im_severe_10hp,
    "iec": motor_efficiency_summary_im_severe_10hp.set_index(["F", "T"]).reindex(IEC_POINT_INDEX).reset_index(),
    "nema": motor_efficiency_summary_im_severe_10hp.set_index(["F", "T"]).reindex(NEMA_POINT_INDEX).reset_index(),
}
summary_columns_im_severe_10hp = [
    "F", "T", *motor_efficiency_columns_im_severe_10hp,
    "Mean", "Minimum", "Maximum", "Range", "Std Dev",
]

im_severe_10hp_point_json = json.dumps({
    mode: json.loads(dataframe[summary_columns_im_severe_10hp].to_json(orient="records"))
    for mode, dataframe in point_sets_im_severe_10hp.items()
})
im_severe_10hp_replicate_json = json.dumps(motor_efficiency_columns_im_severe_10hp)

replicate_plot_im_severe_10hp_html = f"""
<div class="point-filter">
    <label for="points-im-severe-10hp">Operating points</label>
    <select id="points-im-severe-10hp">
        <option value="all">All</option>
        <option value="iec">IEC</option>
        <option value="nema">NEMA</option>
    </select>
</div>
{replicate_plot_im_severe_10hp_html}
<script>
    (() => {{
        const pointSets = {im_severe_10hp_point_json};
        const replicateNames = {im_severe_10hp_replicate_json};
        const select = document.getElementById("points-im-severe-10hp");

        function updatePoints() {{
            const rows = pointSets[select.value] || [];
            const labels = rows.map(row => `F ${{row.F}}% | T ${{row.T}}%`);
            const plot = document.querySelector("#plot-im-severe-10hp .js-plotly-plot");
            if (!plot) return;
            const xValues = replicateNames.map(name => rows.map(row => Number(row[name])));
            const yValues = replicateNames.map(() => labels);
            const customValues = replicateNames.map(() => rows.map(row => [Number(row.F), Number(row.T)]));
            Plotly.restyle(plot, {{
                x: xValues,
                y: yValues,
                customdata: customValues,
            }}, replicateNames.map((_, index) => index));
            Plotly.relayout(plot, {{
                "yaxis.categoryarray": labels,
                "yaxis.categoryorder": "array",
            }});
            updateSummaryTable("summary-im-severe-10hp-table", rows);
            const operatingPlot = document.querySelector("#operating-plot-im-severe-10hp .js-plotly-plot");
            if (operatingPlot) {{
                Plotly.restyle(operatingPlot, {{
                    x: [rows.map(row => Number(row.F))],
                    y: [rows.map(row => Number(row.T))],
                    customdata: [rows.map(row => [Number(row.Mean)])],
                    marker: {{
                        size: 14,
                        color: rows.map(row => Number(row.Mean)),
                        cmin: Math.min(...rows.map(row => Number(row.Mean))),
                        cmax: Math.max(...rows.map(row => Number(row.Mean))),
                        colorscale: "Viridis",
                        showscale: true,
                        colorbar: {{ title: "Mean Motor Efficiency [%]" }},
                    }},
                }}, [0]);
            }}
        }}

        select.addEventListener("change", updatePoints);
    }})();
</script>
"""

data_report_sections = []
table_sections = []
heatmap_sections = []
warning_sections = []

for title, dataframe in report_tables.items():
    if title == "PMASynRM 20hp Motor Efficiency by Operating Point and Replicate":
        data_report_sections.append(f'<section id="plot-20hp">{replicate_plot_html}</section>')
        heatmap_sections.append(
            f'<section id="operating-plot-20hp"><h2>PMASynRM 20hp Mean Motor Efficiency by Operating Point</h2>{operating_plot_20hp_html}</section>'
        )
        table_sections.append(
            f"<section id=\"summary-20hp\"><h2>{title}</h2>"
            f"{dataframe.to_html(index=False, border=0, classes='data-table summary-table', na_rep='—').replace('class=\"dataframe data-table summary-table\"', 'id=\"summary-20hp-table\" class=\"dataframe data-table summary-table\"')}</section>"
        )
    elif title == "PMASynRM 10hp Motor Efficiency by Operating Point and Replicate":
        data_report_sections.append(f'<section id="plot-10hp">{replicate_plot_10hp_html}</section>')
        heatmap_sections.append(
            f'<section id="operating-plot-10hp"><h2>PMASynRM 10hp Mean Motor Efficiency by Operating Point</h2>{operating_plot_10hp_html}</section>'
        )
        table_sections.append(
            f"<section id=\"summary-10hp\"><h2>{title}</h2>"
            f"{dataframe.to_html(index=False, border=0, classes='data-table summary-table', na_rep='—').replace('class=\"dataframe data-table summary-table\"', 'id=\"summary-10hp-table\" class=\"dataframe data-table summary-table\"')}</section>"
        )
    elif title == "IMSevere 10hp Motor Efficiency by Operating Point and Replicate":
        data_report_sections.append(f'<section id="plot-im-severe-10hp">{replicate_plot_im_severe_10hp_html}</section>')
        heatmap_sections.append(
            f'<section id="operating-plot-im-severe-10hp"><h2>IMSevere 10hp Mean Motor Efficiency by Operating Point</h2>{operating_plot_im_severe_10hp_html}</section>'
        )
        table_sections.append(
            f"<section id=\"summary-im-severe-10hp\"><h2>{title}</h2>"
            f"{dataframe.to_html(index=False, border=0, classes='data-table summary-table', na_rep='—').replace('class=\"dataframe data-table summary-table\"', 'id=\"summary-im-severe-10hp-table\" class=\"dataframe data-table summary-table\"')}</section>"
        )
    elif title == "Warnings":
        warning_sections.append(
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
        .point-filter {{ display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.5rem; }}
        .point-filter select {{ min-width: 8rem; padding: 0.4rem 0.6rem; }}
        .summary-table tbody td {{ font-variant-numeric: tabular-nums; }}
        .data-table {{ border-collapse: collapse; }}
        .data-table th, .data-table td {{
            border: 1px solid #ccc; padding: 0.5rem 0.75rem; text-align: left;
        }}
        .data-table th {{ background: #f0f3f5; }}
        .data-table tr:nth-child(even) {{ background: #f8f9fa; }}
        .tabs {{ display: flex; gap: 0.25rem; border-bottom: 2px solid #ccc; margin-top: 1rem; }}
        .tab-button {{
            padding: 0.6rem 1.1rem; border: 1px solid #ccc; border-bottom: none;
            background: #f0f3f5; cursor: pointer; font-size: 1rem; border-radius: 6px 6px 0 0;
        }}
        .tab-button.active {{ background: #fff; font-weight: bold; margin-bottom: -2px; }}
        .tab-panel[hidden] {{ display: none; }}
    </style>
</head>
<body>
    <h1>Motor Efficiency Data Report</h1>
    <nav class="tabs">
        <button class="tab-button active" data-tab="data-reports">Data Reports</button>
        <button class="tab-button" data-tab="tables">Tables</button>
        <button class="tab-button" data-tab="heatmaps">Heatmaps</button>
        <button class="tab-button" data-tab="warnings">Warnings</button>
    </nav>
    <script>
        function showTab(name) {{
            document.querySelectorAll(".tab-panel").forEach(panel => {{
                panel.hidden = panel.id !== name;
            }});
            document.querySelectorAll(".tab-button").forEach(button => {{
                button.classList.toggle("active", button.dataset.tab === name);
            }});
            window.dispatchEvent(new Event("resize"));
        }}

        document.querySelectorAll(".tab-button").forEach(button => {{
            button.addEventListener("click", () => showTab(button.dataset.tab));
        }});

        function updateSummaryTable(tableId, rows) {{
            const table = document.getElementById(tableId);
            if (!table) return;
            const headers = [...table.querySelectorAll("thead th")].map(th => th.textContent.trim());
            const tbody = table.querySelector("tbody");
            tbody.replaceChildren();
            rows.forEach(row => {{
                const tr = document.createElement("tr");
                headers.forEach(header => {{
                    const td = document.createElement("td");
                    const value = row[header];
                    td.textContent = value == null
                        ? ""
                        : (typeof value === "number" ? Number(value).toFixed(header === "F" || header === "T" ? 0 : 2) : value);
                    tr.appendChild(td);
                }});
                tbody.appendChild(tr);
            }});
        }}
    </script>
    <div class="tab-panel" id="data-reports">
        {''.join(data_report_sections)}
    </div>
    <div class="tab-panel" id="tables" hidden>
        {''.join(table_sections)}
    </div>
    <div class="tab-panel" id="heatmaps" hidden>
        {''.join(heatmap_sections)}
    </div>
    <div class="tab-panel" id="warnings" hidden>
        {''.join(warning_sections)}
    </div>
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