# Apple Health Data Analyzer

This script processes health data exported from Apple Health to perform a multi-step analysis, including data cleaning, daily and weekly aggregation, and summary report generation. It is designed to be configurable and adaptable to different datasets with a similar structure.

## Requirements

- Python 3.7+
- The Python libraries listed in `requirements.txt`.

## Setup

1.  **Install Dependencies:**
    
    Before running the script, install the necessary Python libraries using pip:
    
    ```bash
    pip install -r requirements.txt
    ```
    
2.  **Data Directory Structure:**
    
    The script expects a specific directory structure for the input data. You should have a main data directory, and inside it, a separate subfolder for each participant.
    
    ```
    <your_data_directory>/
    ├── participant_1/
    │   ├── ActiveEnergyBurned.csv
    │   ├── StepCount.csv
    │   └── ... (other raw CSV files from Apple Health)
    ├── participant_2/
    │   ├── ActiveEnergyBurned.csv
    │   ├── StepCount.csv
    │   └── ...
    └── database.xlsx
    ```
    
    -   Replace `<your_data_directory>` with the actual path to your data.
    -   `participant_1`, `participant_2`, etc., are the names of the subfolders, each containing the exported CSV files for one person.
    -   `database.xlsx` is an Excel file that should be in the root of your data directory. See the configuration section for more details.

## Configuration

The script is controlled by a `config.json` file, which must be in the same directory as the script. This file allows you to customize the script's behavior without modifying the code.

Here is an overview of the parameters in `config.json`:

-   `data_directory`: **(Required)** The absolute path to your main data directory (e.g., `/Users/stefano/Documents/health_data`).
-   `database_file`: The name of the Excel file in your `data_directory` that contains reference dates for each participant. This file should have two columns: the first with the participant's subfolder name and the second with the reference date (e.g., in `YYYY-MM-DD` format).
-   `debug`: Set to `true` to print detailed debug messages during execution, or `false` to run in quiet mode.
-   `filter_keywords`: A list of keywords used to identify the CSV files to keep for analysis. Files not matching these keywords will be moved out of the participant subfolders.
-   `clean_prefixes`: A list of filename prefixes for CSVs that should be cleaned (i.e., rows with "model:iPhone" will be removed).
-   `aggregation_mean_prefixes`: A list of filename prefixes for metrics that should be averaged per day. Metrics not in this list will be summed up.
-   `iphone_prefixes` and `apple_watch_prefixes`: Lists of filename prefixes used to sort files into `iphone` and `apple_watch` subfolders after daily aggregation.
-   `basal_energy_not_worn_threshold`: The daily Basal Energy value (in kcal) below which a day is considered "not worn."
-   `basal_energy_prefix`: The filename prefix for the Basal Energy Burned CSV file.
-   `analysis_weeks`: The number of weeks to include in the weekly analysis (e.g., 12).
-   `device_worn_summary_step_threshold`: The daily step count below which a day is considered "not worn" or "not carried" for the device summary report.
-   `device_worn_summary_period_days`: The total number of days to analyze for the device worn summary (e.g., 90).
-   `metric_map`: A dictionary to map the long HealthKit metric names to shorter, more readable names for the final summary reports.

## How to Run

Once you have set up your data directory and customized the `config.json` file, you can run the script from your terminal:

```bash
python health_data_analyzer.py
```

The script will process the data in place, creating new subfolders and summary files within your `data_directory`.

## Output

The script generates several outputs inside each participant's subfolder and in the main data directory:

-   **Inside each participant's subfolder:**
    -   `daily_values/`: Contains CSV files with data aggregated by day.
    -   `apple_watch/` and `iphone/`: Contain the daily aggregated files, sorted by device. These folders also include `apple_watch_not_worn.csv`, which lists the dates the watch was likely not worn.
    -   `weekly_value/`: Contains CSV files with data aggregated by week for `mean`, `median`, and `range` (min, max, std).

-   **In the main data directory:**
    -   `weekly_summary_mean.xlsx`: An Excel file summarizing the weekly mean values for all participants and metrics.
    -   `weekly_summary_median.xlsx`: An Excel file summarizing the weekly median values.
    -   `weekly_summary_range.xlsx`: An Excel file summarizing the weekly min, max, and standard deviation values.
    -   `device_worn_summary.xlsx`: An Excel file summarizing the number of days each device (Apple Watch, iPhone) was likely used by each participant.
