# CISE Motors Efficiency

Run the motor efficiency comparison from the repository root:

```powershell
python cise_plot_ieclasses.py
```

The script reads `Data/motor_efficiency_import_data.xlsx` and writes an interactive report to `Reports/cise_plot_ieclasses.html`. It requires `pandas`, `openpyxl`, and `plotly`.