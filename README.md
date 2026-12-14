# DFHP Tool: Project 23433 hybrid heating tool

Python workflow that turns BEopt load simulations and 2022 weather into the three lookup tables (Tables 1-3) used by
the hybrid heating tool, for 78 homes (13 locations x 2 vintages x 3 sizes).

| Folder / file | Contents |
| --- | --- |
| `Main Directory/` | Scripts 0-10, inputs, change log and validation. Start with its [README](Main%20Directory/README_Project_23433_Phase2.md). |
| `Data For Tool/` | Tables 1-3 delivered to the tool, and the wireframe-to-table crosswalk. |
| `23433 Workflow Validation Board.xlsx` | Review findings and how each was resolved. |

## Quick start

```bat
pip install pandas numpy matplotlib openpyxl psychrolib
cd "Main Directory"
python 1_WeatherDataCleaning_07142026.py
python 2_WBandRHCalculation_07142026.py
python 3_Load_fitting_and_design_selection_09292026.py
python 4_Update_input_files_09292026.py
python 5_HP_auto_sizing_09242026.py
python 6_HybHP_Modeling_09282026.py
python 6A_Generate_Table1_Fixed_Switchover_Lookup_10062026.py
python 7_Smart_Cost_Price_Escalation_Analysis_10062026.py
python 8_Smart_Emission_Decarbonization_Analysis_10062026.py
```

The final tables are written to `Main Directory/Final_Results/` (`Fixed_Switchover`, `Smart_Cost`,
`Smart_Emission`). Details and notes are in section 1A of the
[workflow README](Main%20Directory/README_Project_23433_Phase2.md); model changes are in
[CHANGELOG.md](Main%20Directory/CHANGELOG.md).
