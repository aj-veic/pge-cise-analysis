import shutil
import tempfile
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "Data"
AE_INPUT = DATA_DIR / "motor_efficiency_import_data_ae.xlsx"
CISE_INPUT = DATA_DIR / "motor_efficiency_import_data_cise.xlsx"
OUTPUT = DATA_DIR / "motor_efficiency_import_data_all.xlsx"

EXPECTED_COLUMNS = [
	"F",
	"T",
	"Motor efficiency",
	"Drive efficiency",
	"System efficiency",
	"Motor power factor",
	"Drive power factor",
]


def read_matching_sheets(path, should_include):
	with tempfile.TemporaryDirectory() as temp_dir:
		copied_path = Path(temp_dir) / path.name
		shutil.copy2(path, copied_path)

		with pd.ExcelFile(copied_path, engine="openpyxl") as workbook:
			return {
				sheet_name: pd.read_excel(workbook, sheet_name=sheet_name)
				for sheet_name in workbook.sheet_names
				if should_include(sheet_name)
			}


def main():
	for input_path in (AE_INPUT, CISE_INPUT):
		if not input_path.is_file():
			raise FileNotFoundError(input_path)

	tables = {}

	cise_tables = read_matching_sheets(
		CISE_INPUT,
		lambda name: name.endswith(
			(" Temp Stabilized", " IEC 9-2", " NEMA PI")
		),
	)
	tables.update(cise_tables)

	ae_tables = read_matching_sheets(
		AE_INPUT,
		lambda name: name.endswith((" All Points", " IEC Points", " NEMA Points")),
	)
	for source_name, dataframe in ae_tables.items():
		if source_name.endswith(" All Points"):
			motor_name = source_name.removesuffix(" All Points")
			dataset_name = "All"
		elif source_name.endswith(" IEC Points"):
			motor_name = source_name.removesuffix(" IEC Points")
			dataset_name = "IEC 9-2"
		else:
			motor_name = source_name.removesuffix(" NEMA Points")
			dataset_name = "NEMA PI"

		motor_name = motor_name.replace("Replicate ", "Rep ")
		tables[f"{motor_name} {dataset_name}"] = dataframe

	if not cise_tables or not ae_tables:
		raise ValueError("No motor data sheets were found in one of the inputs.")

	for sheet_name, dataframe in tables.items():
		if len(sheet_name) > 31:
			raise ValueError(f"Excel sheet name exceeds 31 characters: {sheet_name}")
		if list(dataframe.columns) != EXPECTED_COLUMNS:
			raise ValueError(
				f"Unexpected columns in {sheet_name}: {list(dataframe.columns)}"
			)

	if len(tables) != len(set(tables)):
		raise ValueError("Duplicate output sheet names were generated.")

	with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
		for sheet_name, dataframe in tables.items():
			dataframe.to_excel(writer, sheet_name=sheet_name, index=False)

	print(f"Excel data tables created: {OUTPUT}")
	print(f"Data sheets: {len(tables)}")
	for sheet_name, dataframe in tables.items():
		print(f"{sheet_name}: {len(dataframe)} operating points")


if __name__ == "__main__":
	main()
