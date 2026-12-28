# PG&E Motors Efficiency Research for West Monroe

Measurements imported and visualized include Motor efficiency, Drive efficiency, System efficiency, Motor power factor and Drive power factor

Motor nameplate information can be found in each dataset and are compiled in pge_motor_summary.csv

Data/
AE/ - Test runs from the Advanced Energy Lab include measurements collected using IEC 61800-9-2 and NEMA PI standards. The data are stored in the Data/AE directory  
CISE/ - Test runs from the CISE Lab include themally-stabilized measurements, measurements collected using IEC 61800-9-2 and NEMA PI standards which are not thermally stabilized. The data are stored in the Data/CISE directory


Scripts/Data Import
- pge_import_cise.py imports data from files in Data/CISE with the CISE specialized file format and saves measurements listed above in motor_efficiency_import_data_cise.xlxs. Shows basic visualizations 
- pge_import_ae.py imports data from files in Data/AE with the AE data importer file format and saves measurements listed above in motor_efficiency_import_data_ae.xlxs. Shows basic visualizations 
- pge_import_all.py imports and saves data in motor_import_data.xlxs. Shows basic visualizations 
All data import files have multiple tabs for easy human inspection


Scripts/Visualization
Plotting scripts are used to import the combined dataset and visualize the data in different ways as well as perform analyses
- pge_plot_measurements.py visualizes raw measurements imported from data files in a heatmap format where the measurement is color coded with legend on right sidebar of plot. Users can choose Dataset (Motor construction and test standard), Measurement and View from dropdown menus. Views include heatmap only, 2D contours and 3D contours. Motor losses are calculated as 1 - motor efficiency. 
- pge_plot_difference.py visualizes differences in measurments from different motor construction types selected by the user and includes losses as 1-efficiency
- pge_plot_linear.py visualizes measurements with magnitude on x-axis by motor type construction type on y-axis where different motor operating points are different plots
- pge_plot_3d_difference.py visualizes 

