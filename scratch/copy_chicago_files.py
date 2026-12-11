"""Copy the Chicago 1980 1800 sqft files (and the shared files they need) out of SharePoint,
keeping the same folder layout. The SharePoint folder is only read, never written."""
import shutil
from pathlib import Path

# Source (read-only SharePoint sync) and destination (local working copy)
SOURCE = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents\General\Application Development\Phase 2\23433")
DEST = Path(r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\Desktop\Ongoing\23433_Hybrid_Heating_Tool\23433_Chicago")

SITE = "Chicago_IL_2022_1980_1800sqft"

# Single files, as paths relative to the project root
FILES = [
    # Handover and config files the scripts read
    "Transition_23433.docx",
    "README_Project_23433_Phase2.md",
    "Design_conditions.csv",
    "site_configurations_ph2_original.csv",
    "site_configurations_ph2.csv",
    "site_configurations_ph2_sizing_log.csv",
    # The 13 pipeline scripts
    "0_Update_all_beopt_simulation_data.py",
    "1_WeatherDataCleaning_07142026.py",
    "2_WBandRHCalculation_07142026.py",
    "3_Load_fitting_and_design_selection_09292026.py",
    "4_Update_input_files_09292026.py",
    "5_HP_auto_sizing_09242026.py",
    "6_HybHP_Modeling_09282026.py",
    "6A_Generate_Table1_Fixed_Switchover_Lookup_10062026.py",
    "7_Smart_Cost_Price_Escalation_Analysis_10062026.py",
    "8_Smart_Emission_Decarbonization_Analysis_10062026.py",
    "9_Plot_Real_HP_COP_vs_OAT_09282026.py",
    "10_Final_validation.py",
    # Scripts 1-2: weather
    "Weather/Chicago_725300-94846-2022",
    "Weather_Cleaned/Chicago_725300-94846-2022_cleaned.csv",
    "Weather_Cleaned/Chicago_725300-94846-2022_cleaned_report.txt",
    "Weather_Cleaned/all_locations_drybulb_dewpoint.csv",
    "Weather_Cleaned/all_locations_DB_DP_RH_WB.csv",
    "Weather_Cleaned/batch_cleaning_summary.csv",
    "Weather_Cleaned/dewpoint_adjustment_summary.csv",
    # Script 0 and 3: BEopt workbooks (1800 is the trace case; 2400 has the raw CSV used for finding F27)
    "Energy Simulation/1800sqft/Chicago,IL-1800sqft_1980 RD.xlsx",
    "Energy Simulation/1800sqft/Chicago,IL-1800sqft_1980 RD.BEopt",
    "Energy Simulation/2400sqft/Chicago,IL-2400sqft_1980 RD.xlsx",
    "Energy Simulation/2400sqft/Raw Data/Chicago,IL-2400sqft_1980.csv",
    "Energy Simulation/2400sqft/Updated Simulation Data/Chicago,IL-2400sqft_1980 RD.xlsx",
    # IECC2006 vintage for 1800 and 2400 sqft (needed so script 3 makes design loads for them)
    "Energy Simulation/1800sqft/Chicago,IL-1800sqft_IECC2006 RD.xlsx",
    "Energy Simulation/1800sqft/Chicago,IL-1800sqft_IECC2006 RD.BEopt",
    "Energy Simulation/2400sqft/Chicago,IL-2400sqft_IECC2006 RD.xlsx",
    "Energy Simulation/2400sqft/Chicago,IL-2400sqft_IECC2006 RD.BEopt",
    # 3000 sqft: the size script 0 is set to by default (BUILDING_SIZES = ["3000sqft"])
    "Energy Simulation/3000sqft/Chicago,IL-3000sqft_1980 RD.xlsx",
    "Energy Simulation/3000sqft/Chicago,IL-3000sqft_1980 RD.BEopt",
    "Energy Simulation/3000sqft/Chicago,IL-3000sqft_IECC2006 RD.xlsx",
    "Energy Simulation/3000sqft/Chicago,IL-3000sqft_IECC2006 RD.BEopt",
    "Energy Simulation/3000sqft/Raw Data/Chicago,IL-3000sqft_1980.csv",
    "Energy Simulation/3000sqft/Raw Data/Chicago,IL-3000sqft_IECC2006.csv",
    # Script 3 outputs
    "Energy Simulation/Load_Fit_Results_All_Sizes/all_files_fit_summary.csv",
    "Energy Simulation/Load_Fit_Results_All_Sizes/all_files_design_condition_selection.csv",
    # Script 4: inputs and outputs
    "Site_Input/Chicago_IL_2022_1980.csv",
    "Site_Input/Energy_factor_Chicago_IL_2022.csv",
    "Updated_Input_Files/Energy_factor_Chicago_IL_2022.csv",
    "Updated_Input_Files/1800sqft/Chicago_IL_2022_1980_1800sqft.csv",
    "Updated_Input_Files/1800sqft/update_input_files_summary.csv",
    # Lookup tables (all sites in one file each)
    "Script6_Table1_Fixed_Switchover/Table1_Fixed_Switchover_Lookup_All_Sites.csv",
    "Script7_Smart_Cost_Analysis/Table2_Smart_Cost_Price_Ratio_Lookup_All_Sites.csv",
    "Script7_Smart_Cost_Analysis/Table2_All_Cases_EG_Switchover_Analysis.csv",
    "Script8_Smart_Emission_Decarbonization/Decarbonization_Multipliers_15Year.csv",
    "Script8_Smart_Emission_Decarbonization/Table3_Smart_Emission_Decarbonization_15Year_Lookup_All_Sites.csv",
    "Script8_Smart_Emission_Decarbonization/Table3_Smart_Emission_Decarbonization_15Year_Summary_All_Sites.csv",
    # Script 9 plot for this case
    "Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/All_HPs_By_Site_Case/Chicago_IL_Vintage_1980_1800sqft_All_HP_Heating_Cooling_Derated_COP_vs_OAT.png",
    "Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/Heating_Cooling_Derated_HP_COP_Site_Summary.csv",
    # Script 10
    "Tool validation/annual_results_all_strategies.csv",
    "Tool validation/lifecycle_summary_all_strategies.csv",
    "Tool validation/Validation summary.xlsx",
    "Tool validation/Validation summary_Meng.xlsx",
]

# Whole per-site folders
FOLDERS = [
    "Batch_Results_Phase 2/" + SITE,
    "Script6_Table1_Fixed_Switchover/" + SITE,
    "Script7_Smart_Cost_Analysis/" + SITE,
    "Script8_Smart_Emission_Decarbonization/" + SITE,
]

# Script 9 per-HP plots for Chicago
for hp in ["ccASHP", "COP_King", "CS_HP", "HS_HP", "Mild_Master"]:
    FILES.append("Script9_HP_Heating_Cooling_Derated_COP_vs_OAT/By_Location/" + hp + "/Chicago_IL.png")

# Script 3 load-fit outputs for Chicago 3000 sqft (only the Chicago files, not the whole folder)
FIT_FOLDER_3000 = "Energy Simulation/3000sqft/Load_Fit_Results"
for item in (SOURCE / FIT_FOLDER_3000).glob("Chicago*"):
    if item.is_file():
        FILES.append(FIT_FOLDER_3000 + "/" + item.name)

# Make the empty output folder too, so the layout matches SharePoint
EMPTY_FOLDERS = ["Energy Simulation/3000sqft/Updated Simulation Data"]


def long_path(path):
    """Add the Windows long-path prefix so paths over 260 characters still work."""
    return Path("\\\\?\\" + str(path.resolve()))


def copy_one(relative):
    """Copy one file from SOURCE to DEST at the same relative path; return its size in bytes."""
    src = SOURCE / relative
    dst = DEST / relative
    # Make the destination folder
    long_path(dst.parent).mkdir(parents=True, exist_ok=True)
    # Copy content and timestamps
    shutil.copy2(long_path(src), long_path(dst))
    return long_path(dst).stat().st_size


# Expand the folders into individual files
all_files = list(FILES)
for folder in FOLDERS:
    folder_path = long_path(SOURCE / folder)
    for item in folder_path.rglob("*"):
        if item.is_file():
            # Turn the absolute path back into a path relative to SOURCE
            relative = Path(folder) / item.relative_to(folder_path)
            all_files.append(str(relative))

# Copy everything and report
copied = 0
skipped = 0
total_bytes = 0
missing = []
for relative in all_files:
    src_path = long_path(SOURCE / relative)
    dst_path = long_path(DEST / relative)
    # Note files that are not on SharePoint
    if not src_path.exists():
        missing.append(relative)
        continue
    # Skip files already copied (same size and same timestamp)
    if dst_path.exists():
        same_size = src_path.stat().st_size == dst_path.stat().st_size
        same_time = int(src_path.stat().st_mtime) == int(dst_path.stat().st_mtime)
        if same_size and same_time:
            skipped = skipped + 1
            continue
    size = copy_one(relative)
    copied = copied + 1
    total_bytes = total_bytes + size

# Create the empty folders
for folder in EMPTY_FOLDERS:
    long_path(DEST / folder).mkdir(parents=True, exist_ok=True)

print("Already up to date (skipped):", skipped)
print("Copied files:", copied)
print("Total MB:", round(total_bytes / 1e6, 1))
print("Missing:", len(missing))
for m in missing:
    print("   ", m)
