"""Re-run a COPY of Script 6 for the Chicago 1980 1800 sqft site, writing only to scratch."""
import importlib.util
import shutil
import sys
from pathlib import Path

import pandas as pd

# Folder that holds the original (read-only) SharePoint project files
SOURCE_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\23433 Res Space Heating Tool - Phase 2 - Documents"
    r"\General\Application Development\Phase 2\23433"
)

# Scratch folder where the copy of the script and all outputs go
SCRATCH_DIR = Path(
    r"C:\Users\TAhsan\OneDrive - Institute of Gas Technology\Desktop\Ongoing\23433_Hybrid_Heating_Tool\scratch"
)

SITE_NAME = "Chicago_IL_2022_1980_1800sqft"


def load_engine_copy():
    """Copy Script 6 into scratch and import it as a module named 'engine6'."""
    # Copy the script so we never execute the original in place
    source_script = SOURCE_DIR / "6_HybHP_Modeling_09282026.py"
    copied_script = SCRATCH_DIR / "engine6_copy.py"
    shutil.copyfile(source_script, copied_script)

    # Import the copied file as a module (main() is guarded, so nothing runs on import)
    spec = importlib.util.spec_from_file_location("engine6", copied_script)
    module = importlib.util.module_from_spec(spec)
    sys.modules["engine6"] = module
    spec.loader.exec_module(module)
    return module


def main():
    """Run the Chicago site with inputs read from SharePoint and outputs written to scratch."""
    engine = load_engine_copy()

    # Point inputs at the read-only source folder (absolute path, read only)
    engine.INPUT_ROOT = SOURCE_DIR / "Updated_Input_Files"

    # Point outputs at scratch
    engine.OUTPUT_ROOT = SCRATCH_DIR / "rerun_outputs"

    # Turn off plots to save time
    engine.PLOT_OUTPUTS = False
    engine.SAVE_OUTPUTS = True

    # Load all site rows from the real config file (read only)
    config_path = SOURCE_DIR / "site_configurations_ph2.csv"
    all_sites = engine.load_site_configurations(config_path, active_only=False)

    # Keep only the Chicago 1980 1800 sqft row
    chicago_site = None
    for site in all_sites:
        if site["site_name"] == SITE_NAME:
            chicago_site = site
    if chicago_site is None:
        raise ValueError("Chicago site not found in config")

    print("Sizing:", chicago_site["sizing"])

    # Show which input files the engine resolves
    load_file, factor_file = engine.derive_input_paths(SITE_NAME)
    print("Load file:", load_file)
    print("Factor file:", factor_file)

    # Run the site
    engine.run_site(chicago_site)
    print("Done")


if __name__ == "__main__":
    main()
