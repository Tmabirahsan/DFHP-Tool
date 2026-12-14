# Created by Meng Kong to clean isd-lite weather data and extract the drybulb Temp and dewpoint 
# Temp from the weather files downloaded from https://www.ncei.noaa.gov/pub/data/noaa/isd-lite/, 
# 06/09/2026
# 1. If dry-bulb or dew-point temperature in a row is coded as -9999, treats the whole weather 
# row as missing.
# 2. Fills missing weather rows from the previous valid hour; if missing rows occur at the 
# beginning, fills them from the next valid hour.
# 3. Cleans missing auxiliary weather variables cell-by-cell so precipitation/sky/wind fields 
# do not erase whole location files.
# 4. Checks whether every hour in the year exists and adds missing hourly rows.
# 5. Saves one cleaned CSV and one cleaning report for each location.
# 6. Generates one combined CSV file containing hourly dry-bulb temperature and dewpoint
# temperature for all locations.

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import Literal

import pandas as pd


COLUMNS = [
    "year",
    "month",
    "day",
    "hour",
    "air_temp_c_x10",
    "dew_point_c_x10",
    "sea_level_pressure_hpa_x10",
    "wind_direction_deg",
    "wind_speed_mps_x10",
    "sky_cover_code",
    "precip_1hr_mm_x10",
    "precip_6hr_mm_x10",
]

DATA_COLUMNS = COLUMNS[4:]

# If either of these is missing (only for drybulb and dewpoint columns) for a timestamp, the whole weather-data row
# should be copied from the previous/next valid row to avoid mixing dry-bulb
# and dew-point values from different timestamps.
ROW_MISSING_CHECK_COLUMNS = [
    "air_temp_c_x10",
    "dew_point_c_x10",
]

MISSING_VALUE = -9999

SCALE_10_COLUMNS = {
    "air_temp_c_x10": "air_temp_c",
    "dew_point_c_x10": "dew_point_c",
    "sea_level_pressure_hpa_x10": "sea_level_pressure_hpa",
    "wind_speed_mps_x10": "wind_speed_mps",
    "precip_1hr_mm_x10": "precip_1hr_mm",
    "precip_6hr_mm_x10": "precip_6hr_mm",
}


def read_isd_lite(input_path: str | Path) -> pd.DataFrame:
    """Read one ISD-Lite file into a pandas DataFrame."""
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    df = pd.read_csv(
        input_path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype="Int64",
        engine="python",
    )

    if df.empty:
        raise ValueError(f"Input file is empty: {input_path}")

    df["datetime"] = pd.to_datetime(
        dict(year=df["year"], month=df["month"], day=df["day"], hour=df["hour"]),
        errors="coerce",
    )

    invalid_time_rows = df[df["datetime"].isna()]
    if not invalid_time_rows.empty:
        first_bad_index = int(invalid_time_rows.index[0])
        raise ValueError(
            f"Some rows have invalid year/month/day/hour values. "
            f"First invalid row index is {first_bad_index}."
        )

    return df.sort_values("datetime").reset_index(drop=True)

def infer_single_year(df: pd.DataFrame) -> int:
    """Infer the year and ensure the file contains only one year."""
    years = sorted(int(y) for y in df["year"].dropna().unique().tolist())
    if len(years) != 1:
        raise ValueError(f"Expected exactly one year in the file, but found: {years}")
    return years[0]

def expected_hourly_index(year: int) -> pd.DatetimeIndex:
    """Return every hourly timestamp for a calendar year."""
    return pd.date_range(
        start=f"{year}-01-01 00:00:00",
        end=f"{year}-12-31 23:00:00",
        freq="h",
    )

def add_unscaled_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add human-readable columns converted using NOAA scaling factors."""
    df = df.copy()
    for raw_col, new_col in SCALE_10_COLUMNS.items():
        df[new_col] = df[raw_col].astype("Float64") / 10.0

    df["wind_direction_degree"] = df["wind_direction_deg"]
    df["sky_cover"] = df["sky_cover_code"]
    return df

# function to clean the original isd_lite data
def clean_isd_lite(
    df: pd.DataFrame,
    year: int | None = None,
    leading_fill: Literal["none", "next"] = "next",
    add_unscaled: bool = True,
) -> tuple[pd.DataFrame, dict]:
    """Clean one ISD-Lite hourly weather file."""
    if year is None:
        year = infer_single_year(df)

    raw_row_count = len(df)
    expected_index = expected_hourly_index(year)

    duplicate_mask = df["datetime"].duplicated(keep=False)
    duplicate_timestamps = sorted(df.loc[duplicate_mask, "datetime"].astype(str).unique().tolist())
    if duplicate_timestamps:
        df = df.drop_duplicates(subset="datetime", keep="first").copy()

    original_timestamps = pd.DatetimeIndex(df["datetime"])
    # Find the hours that are missing
    missing_hours = expected_index.difference(original_timestamps)
    extra_hours = original_timestamps.difference(expected_index)
    missing_code_counts_before = (df[DATA_COLUMNS] == MISSING_VALUE).sum().astype(int).to_dict()

    df = df.copy()

    # If dry-bulb or dew-point temperature is missing in a timestamped row,
    # treat the whole weather-data row as missing. This avoids mixing dry-bulb
    # temperature from one hour with dew point from another hour, which can
    # create physically impossible combinations such as dew point > dry bulb.
    row_has_missing_code = df[ROW_MISSING_CHECK_COLUMNS].eq(MISSING_VALUE).any(axis=1)
    rows_with_any_missing_code_before = int(row_has_missing_code.sum())

    # Set all weather-data columns in those rows to NA. The timestamp columns
    # are kept, and the weather-data values will be filled as a complete row
    # from the previous available valid hour after reindexing.
    df.loc[row_has_missing_code, DATA_COLUMNS] = pd.NA

    # For rows where dry-bulb and dew point are valid, still clean any missing
    # auxiliary values cell-by-cell. This keeps the previous behavior for
    # non-temperature fields without letting them erase the whole row.
    df[DATA_COLUMNS] = df[DATA_COLUMNS].replace(MISSING_VALUE, pd.NA)

    indexed = df.set_index("datetime").reindex(expected_index)
    indexed.index.name = "datetime"
    indexed["row_was_inserted"] = ~indexed.index.isin(original_timestamps)

    # Rebuild timestamp columns for inserted rows.
    indexed["year"] = indexed.index.year
    indexed["month"] = indexed.index.month
    indexed["day"] = indexed.index.day
    indexed["hour"] = indexed.index.hour

    na_counts_before_fill = indexed[DATA_COLUMNS].isna().sum().astype(int).to_dict()

    # Main cleaning rule:
    # 1. Fill missing weather-data rows from the previous valid weather row.
    # 2. If the missing weather-data rows are at the very beginning of the file,
    #    there is no previous row, so fill those leading rows from the next valid
    #    weather row when leading_fill == "next".
    indexed[DATA_COLUMNS] = indexed[DATA_COLUMNS].ffill()

    leading_na_after_ffill = indexed[DATA_COLUMNS].isna().sum().astype(int).to_dict()
    leading_rows_missing_after_ffill = int(indexed[DATA_COLUMNS].isna().any(axis=1).sum())

    if leading_fill == "next":
        # Only affects missing values at the very beginning where no row-above exists.
        # Because rows with any -9999 were converted to full missing weather rows,
        # this fills the entire leading weather row from the next valid weather row.
        indexed[DATA_COLUMNS] = indexed[DATA_COLUMNS].bfill()

    remaining_na_after_cleaning = indexed[DATA_COLUMNS].isna().sum().astype(int).to_dict()

    # Final physical-consistency check for psychrometric calculations.
    # This does not modify data; it only reports remaining problematic rows.
    invalid_dewpoint_mask = (
        indexed["air_temp_c_x10"].notna()
        & indexed["dew_point_c_x10"].notna()
        & (indexed["dew_point_c_x10"] > indexed["air_temp_c_x10"])
    )
    invalid_dewpoint_after_cleaning = int(invalid_dewpoint_mask.sum())
    invalid_dewpoint_timestamps = [
        str(x) for x in indexed.index[invalid_dewpoint_mask].tolist()[:50]
    ]

    for col in COLUMNS:
        indexed[col] = indexed[col].astype("Int64")

    # Only export the columns that will be used for analysis
    cleaned_df = indexed.reset_index()[["datetime"] + COLUMNS + ["row_was_inserted"]]

    # add the real temperature data (divided by the scale 10)
    if add_unscaled:
        cleaned_df = add_unscaled_columns(cleaned_df)

    report = {
        "year": year,
        "raw_row_count": raw_row_count,
        "rows_after_duplicate_removal": len(df),
        "expected_hourly_rows": len(expected_index),
        "cleaned_row_count": len(cleaned_df),
        "missing_hour_count": len(missing_hours),
        "missing_hours": [str(x) for x in missing_hours],
        "extra_hour_count": len(extra_hours),
        "extra_hours": [str(x) for x in extra_hours],
        "duplicate_timestamp_count": len(duplicate_timestamps),
        "duplicate_timestamps": duplicate_timestamps,
        "missing_code_counts_before_cleaning": missing_code_counts_before,
        "row_missing_check_columns": ROW_MISSING_CHECK_COLUMNS,
        "rows_with_any_missing_code_before_cleaning": rows_with_any_missing_code_before,
        "na_counts_before_forward_fill": na_counts_before_fill,
        "leading_na_after_forward_fill": leading_na_after_ffill,
        "leading_rows_missing_after_forward_fill": leading_rows_missing_after_ffill,
        "remaining_na_after_cleaning": remaining_na_after_cleaning,
        "invalid_dewpoint_after_cleaning": invalid_dewpoint_after_cleaning,
        "invalid_dewpoint_timestamps_first_50": invalid_dewpoint_timestamps,
        "leading_fill_method": leading_fill,
        "added_unscaled_columns": add_unscaled,
    }

    return cleaned_df, report

# export a data cleaning report (in Weather_Cleaned folder, end with "cleaned_report") for 
# each location to summarize what we did to the weather file 
def save_report(report: dict, report_path: str | Path, input_file: str | Path, output_file: str | Path) -> None:
    """Save a report for each cleaned file."""
    report_path = Path(report_path)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    lines.append("ISD-Lite Cleaning Report")
    lines.append("========================")
    lines.append(f"Input file: {input_file}")
    lines.append(f"Output file: {output_file}")
    lines.append(f"Year: {report['year']}")
    lines.append(f"Raw row count: {report['raw_row_count']}")
    lines.append(f"Rows after duplicate removal: {report['rows_after_duplicate_removal']}")
    lines.append(f"Expected hourly rows: {report['expected_hourly_rows']}")
    lines.append(f"Cleaned row count: {report['cleaned_row_count']}")
    lines.append(f"Missing hourly rows added: {report['missing_hour_count']}")

    if report["missing_hours"]:
        lines.append("Missing hours added:")
        lines.extend([f"  - {x}" for x in report["missing_hours"]])
    else:
        lines.append("Missing hours added: none")

    lines.append(f"Extra timestamps outside target year: {report['extra_hour_count']}")
    if report["extra_hours"]:
        lines.extend([f"  - {x}" for x in report["extra_hours"]])

    lines.append(f"Duplicate timestamp count: {report['duplicate_timestamp_count']}")
    if report["duplicate_timestamps"]:
        lines.append("Duplicate timestamps found. The first row was kept:")
        lines.extend([f"  - {x}" for x in report["duplicate_timestamps"]])

    lines.append("")
    lines.append(f"Missing-value code cleaned: {MISSING_VALUE}")
    lines.append("Original -9999 counts before cleaning:")
    for col, count in report["missing_code_counts_before_cleaning"].items():
        lines.append(f"  - {col}: {count}")

    lines.append(
        "Columns used to decide whether the full weather row should be replaced: "
        f"{', '.join(report['row_missing_check_columns'])}"
    )
    lines.append(
        f"Rows treated as full missing weather rows because at least one of those "
        f"columns was -9999: {report['rows_with_any_missing_code_before_cleaning']}"
    )

    lines.append("")
    lines.append("NA counts before forward-fill, including inserted rows:")
    for col, count in report["na_counts_before_forward_fill"].items():
        lines.append(f"  - {col}: {count}")

    lines.append("")
    lines.append("Leading NA counts after forward-fill only:")
    for col, count in report["leading_na_after_forward_fill"].items():
        lines.append(f"  - {col}: {count}")
    lines.append(
        "Rows still missing after forward-fill only, usually leading rows before "
        f"the first valid weather row: {report['leading_rows_missing_after_forward_fill']}"
    )

    lines.append("")
    lines.append(f"Leading-fill method: {report['leading_fill_method']}")
    lines.append("Remaining NA counts after cleaning:")
    for col, count in report["remaining_na_after_cleaning"].items():
        lines.append(f"  - {col}: {count}")

    lines.append("")
    lines.append(
        "Rows where dew point is still above dry bulb after cleaning: "
        f"{report['invalid_dewpoint_after_cleaning']}"
    )
    if report["invalid_dewpoint_timestamps_first_50"]:
        lines.append("First invalid dewpoint timestamps, up to 50 shown:")
        lines.extend([f"  - {x}" for x in report["invalid_dewpoint_timestamps_first_50"]])

    lines.append("")
    lines.append(f"Added unscaled physical-unit columns: {report['added_unscaled_columns']}")

    report_path.write_text("\n".join(lines), encoding="utf-8")

# function for finding all the file from the input folder
def find_weather_files(input_folder: str | Path, pattern: str = "*-2022") -> list[Path]:
    """Find raw weather files in the input folder."""
    input_folder = Path(input_folder)
    if not input_folder.exists():
        raise FileNotFoundError(f"Input folder does not exist: {input_folder}")
    if not input_folder.is_dir():
        raise NotADirectoryError(f"Input path is not a folder: {input_folder}")

    # find the file ending with "-2022"
    files = [p for p in input_folder.glob(pattern) if p.is_file()]

    # Avoid re-cleaning previous output files if the same folder is used for input and output.
    files = [
        p for p in files
        if not p.name.endswith("_cleaned.csv")
        and not p.name.endswith("_cleaned_report.txt")
        and p.name != "batch_cleaning_summary.csv"
        and p.name != "all_locations_drybulb_dewpoint.csv"
        and p.name != "all_locations_drybulb_dewpoint_long.csv"
    ]

    return sorted(files)


def location_name_from_file(input_path: str | Path) -> str:
    """
    Extract the location name from a file name such as:
        Buffalo_725280-14733-2022 -> Buffalo
        Long Branch_724075-13735-2022 -> Long Branch
        Washington DC_724030-93738-2022 -> Washington DC
    """
    name = Path(input_path).name
    if "_" in name:
        return name.rsplit("_", 1)[0].strip()
    return name.strip()


def safe_column_name(text: str) -> str:
    """Convert a location name into a safe CSV column-name prefix."""
    text = text.strip()
    text = re.sub(r"[^0-9A-Za-z]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text


def build_temperature_timeseries(
    cleaned_df: pd.DataFrame,
    location_file: str | Path,
    output_units: Literal["c", "f", "both"] = "c",
    combined_format: Literal["wide", "long"] = "wide",
) -> pd.DataFrame:
    """
    Build a temperature-only DataFrame for one location.
    The source ISD-Lite dry-bulb and dewpoint columns are scaled by 10.
    This function always converts them to physical temperature units, even if the
    full cleaned output file is saved without add_unscaled_columns.
    """
    location = location_name_from_file(location_file)
    location_prefix = safe_column_name(location)

    drybulb_c = cleaned_df["air_temp_c_x10"].astype("Float64") / 10.0
    dewpoint_c = cleaned_df["dew_point_c_x10"].astype("Float64") / 10.0

    if combined_format == "long":
        out = pd.DataFrame(
            {
                "datetime": cleaned_df["datetime"],
                "location": location,
                "drybulb_c": drybulb_c,
                "dewpoint_c": dewpoint_c,
            }
        )
        if output_units in {"f", "both"}:
            out["drybulb_f"] = out["drybulb_c"] * 9.0 / 5.0 + 32.0
            out["dewpoint_f"] = out["dewpoint_c"] * 9.0 / 5.0 + 32.0
        if output_units == "f":
            out = out.drop(columns=["drybulb_c", "dewpoint_c"])
        return out

    # Default wide format: one row per hour, two columns per location.
    out = pd.DataFrame({"datetime": cleaned_df["datetime"]})
    if output_units in {"c", "both"}:
        out[f"{location_prefix}_drybulb_c"] = drybulb_c
        out[f"{location_prefix}_dewpoint_c"] = dewpoint_c
    if output_units in {"f", "both"}:
        out[f"{location_prefix}_drybulb_f"] = drybulb_c * 9.0 / 5.0 + 32.0
        out[f"{location_prefix}_dewpoint_f"] = dewpoint_c * 9.0 / 5.0 + 32.0
    return out


def combine_temperature_timeseries(
    temperature_frames: list[pd.DataFrame],
    combined_format: Literal["wide", "long"] = "wide",
) -> pd.DataFrame:
    """Combine all location temperature DataFrames into one file."""
    if not temperature_frames:
        raise ValueError("No successful temperature data were available to combine.")

    if combined_format == "long":
        combined = pd.concat(temperature_frames, ignore_index=True)
        combined = combined.sort_values(["datetime", "location"]).reset_index(drop=True)
        return combined

    combined = temperature_frames[0]
    for frame in temperature_frames[1:]:
        combined = combined.merge(frame, on="datetime", how="outer")

    combined = combined.sort_values("datetime").reset_index(drop=True)
    return combined


def clean_one_file(
    input_path: Path,
    output_folder: Path,
    leading_fill: Literal["none", "next"],
    add_unscaled: bool,
) -> tuple[dict, pd.DataFrame]:
    """Clean one file and return one row for the batch summary plus the cleaned data."""
    output_folder.mkdir(parents=True, exist_ok=True)

    output_csv = output_folder / f"{input_path.name}_cleaned.csv"
    output_report = output_folder / f"{input_path.name}_cleaned_report.txt"

    raw_df = read_isd_lite(input_path)
    cleaned_df, report = clean_isd_lite(
        raw_df,
        leading_fill=leading_fill,
        add_unscaled=add_unscaled,
    )

    cleaned_df.to_csv(output_csv, index=False)
    save_report(report, output_report, input_path, output_csv)

    remaining_na_total = int(sum(report["remaining_na_after_cleaning"].values()))
    original_missing_code_total = int(sum(report["missing_code_counts_before_cleaning"].values()))
    rows_with_any_missing_code = int(report["rows_with_any_missing_code_before_cleaning"])
    invalid_dewpoint_after_cleaning = int(report["invalid_dewpoint_after_cleaning"])
    leading_rows_filled_from_next = int(report["leading_rows_missing_after_forward_fill"]) if leading_fill == "next" else 0

    summary_row = {
        "location_file": input_path.name,
        "location": location_name_from_file(input_path),
        "year": report["year"],
        "raw_rows": report["raw_row_count"],
        "expected_hourly_rows": report["expected_hourly_rows"],
        "cleaned_rows": report["cleaned_row_count"],
        "missing_hours_added": report["missing_hour_count"],
        "duplicate_timestamps": report["duplicate_timestamp_count"],
        "extra_hours_outside_year": report["extra_hour_count"],
        "original_9999_values": original_missing_code_total,
        "rows_with_any_9999_value": rows_with_any_missing_code,
        "leading_rows_filled_from_next": leading_rows_filled_from_next,
        "remaining_na_after_cleaning": remaining_na_total,
        "invalid_dewpoint_after_cleaning": invalid_dewpoint_after_cleaning,
        "cleaned_csv": str(output_csv),
        "report_txt": str(output_report),
        "status": "success",
        "error": "",
    }

    return summary_row, cleaned_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch clean NOAA ISD-Lite hourly weather files.")
    parser.add_argument(
        "--input-folder",
        default="Weather",
        help="Folder containing raw weather files. Default: Weather",
    )
    parser.add_argument(
        "--output-folder",
        default="Weather_Cleaned",
        help="Folder to save cleaned CSV files and reports. Default: Weather_Cleaned",
    )
    parser.add_argument(
        "--pattern",
        default="*-2022",
        help="File pattern to process. Default: *-2022",
    )
    parser.add_argument(
        "--leading-fill",
        choices=["none", "next"],
        default="next",
        help=(
            "How to handle missing values at the beginning of the year. "
            "'none' keeps them as NA. 'next' fills them from the next valid row. Default: next."
        ),
    )
    parser.add_argument(
        "--add-unscaled-columns",
        action="store_true",
        help="Add physical-unit columns such as air_temp_c, dew_point_c, wind_speed_mps.",
    )
    parser.add_argument(
        "--combined-temperature-file",
        default="all_locations_drybulb_dewpoint.csv",
        help=(
            "Name of the combined output CSV with dry-bulb and dewpoint temperatures "
            "for all locations. It will be saved in the output folder. "
            "Default: all_locations_drybulb_dewpoint.csv"
        ),
    )
    parser.add_argument(
        "--combined-temperature-format",
        choices=["wide", "long"],
        default="wide",
        help=(
            "Format of the combined temperature file. "
            "wide = one row per hour with two columns per location. "
            "long = one row per hour per location. Default: wide."
        ),
    )
    parser.add_argument(
        "--temperature-units",
        choices=["c", "f", "both"],
        default="c",
        help="Temperature units in the combined file: c, f, or both. Default: c.",
    )
    parser.add_argument(
        "--skip-combined-temperature-file",
        action="store_true",
        help="Clean each file, but do not generate the combined dry-bulb/dewpoint file.",
    )
    parser.add_argument(
        "--stop-on-error",
        action="store_true",
        help="Stop the whole batch if any one file fails. By default, continue to the next file.",
    )

    args = parser.parse_args()

    input_folder = Path(args.input_folder)
    output_folder = Path(args.output_folder)
    files = find_weather_files(input_folder, args.pattern)

    if not files:
        raise FileNotFoundError(
            f"No files found in {input_folder} using pattern {args.pattern}. "
            "Check the folder path and file names."
        )

    print(f"Found {len(files)} weather files to clean.")
    print(f"Input folder: {input_folder}")
    print(f"Output folder: {output_folder}")
    print("")

    summary_rows: list[dict] = []
    temperature_frames: list[pd.DataFrame] = []

    for i, input_path in enumerate(files, start=1):
        print(f"[{i}/{len(files)}] Cleaning {input_path.name} ...")
        try:
            row, cleaned_df = clean_one_file(
                input_path=input_path,
                output_folder=output_folder,
                leading_fill=args.leading_fill,
                add_unscaled=args.add_unscaled_columns,
            )

            if not args.skip_combined_temperature_file:
                temp_frame = build_temperature_timeseries(
                    cleaned_df=cleaned_df,
                    location_file=input_path,
                    output_units=args.temperature_units,
                    combined_format=args.combined_temperature_format,
                )
                temperature_frames.append(temp_frame)

            print(
                f"    Done. Cleaned rows={row['cleaned_rows']}, "
                f"missing hours added={row['missing_hours_added']}, "
                f"original -9999 values={row['original_9999_values']}, "
                f"rows with missing drybulb/dewpoint={row['rows_with_any_9999_value']}, "
                f"leading rows filled from next={row['leading_rows_filled_from_next']}, "
                f"invalid dewpoint rows after cleaning={row['invalid_dewpoint_after_cleaning']}"
            )
        except Exception as exc:
            row = {
                "location_file": input_path.name,
                "location": location_name_from_file(input_path),
                "year": "",
                "raw_rows": "",
                "expected_hourly_rows": "",
                "cleaned_rows": "",
                "missing_hours_added": "",
                "duplicate_timestamps": "",
                "extra_hours_outside_year": "",
                "original_9999_values": "",
                "rows_with_any_9999_value": "",
                "leading_rows_filled_from_next": "",
                "remaining_na_after_cleaning": "",
                "invalid_dewpoint_after_cleaning": "",
                "cleaned_csv": "",
                "report_txt": "",
                "status": "failed",
                "error": str(exc),
            }
            print(f"    FAILED: {exc}")
            if args.stop_on_error:
                raise

        summary_rows.append(row)

    output_folder.mkdir(parents=True, exist_ok=True)
    summary_path = output_folder / "batch_cleaning_summary.csv"
    pd.DataFrame(summary_rows).to_csv(summary_path, index=False)

    if not args.skip_combined_temperature_file:
        if temperature_frames:
            combined_temperature_df = combine_temperature_timeseries(
                temperature_frames,
                combined_format=args.combined_temperature_format,
            )
            combined_temperature_path = output_folder / args.combined_temperature_file
            combined_temperature_df.to_csv(combined_temperature_path, index=False)
            print(f"Combined dry-bulb/dewpoint file saved to: {combined_temperature_path}")
        else:
            print("Combined dry-bulb/dewpoint file was not created because no files were cleaned successfully.")

    success_count = sum(1 for row in summary_rows if row["status"] == "success")
    failed_count = sum(1 for row in summary_rows if row["status"] == "failed")

    print("")
    print("Batch cleaning finished.")
    print(f"Successful files: {success_count}")
    print(f"Failed files: {failed_count}")
    print(f"Summary saved to: {summary_path}")


if __name__ == "__main__":
    main()
