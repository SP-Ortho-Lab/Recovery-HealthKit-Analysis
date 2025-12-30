import os
import csv
import io
import shutil
import datetime
import statistics
import pandas as pd
import json
from pathlib import Path

def load_config(config_path='config.json'):
    """Loads the configuration file."""
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"Error: Configuration file not found at {config_path}")
        return None
    except json.JSONDecodeError:
        print(f"Error: Could not decode JSON from {config_path}")
        return None

############################
# 1) filter_csv_files_in_subfolders
############################

def filter_csv_files_in_subfolders(root_dir, config, debug=True):
    """
    Scans each subfolder of `root_dir` for CSV files.
    Moves files that do NOT match the keywords list OUTSIDE (to root_dir),
    leaving only the matched files in their original subfolders.
    """
    keywords = config.get("filter_keywords", [])
    if not keywords:
        print("Warning: No 'filter_keywords' found in config. Skipping filtering.")
        return

    root_path = Path(root_dir)
    if debug:
        print(f"[DEBUG] Looking into root directory: {root_path}")

    for entry in root_path.iterdir():
        if entry.is_dir() and not entry.name.startswith("."):
            if debug:
                print(f"\n[DEBUG] Processing subfolder: {entry}")

            for file_path in entry.glob("*.csv"):
                if any(keyword in file_path.name for keyword in keywords):
                    if debug:
                        print(f"    [DEBUG] Keeping: {file_path.name}")
                else:
                    new_location = root_path / file_path.name
                    if debug:
                        print(f"    [DEBUG] Moving OUT: {file_path.name} -> {root_path}")
                    shutil.move(str(file_path), str(new_location))


############################
# 2) clean_csv_files
############################

def clean_csv_files(root_dir, config, debug=True):
    """
    For each subfolder, remove rows containing 'model:iPhone'
    in CSVs that start with certain prefixes.
    """
    valid_prefixes = config.get("clean_prefixes", [])
    if not valid_prefixes:
        print("Warning: No 'clean_prefixes' found in config. Skipping cleaning.")
        return

    root_path = Path(root_dir)
    for entry in root_path.iterdir():
        if entry.is_dir() and not entry.name.startswith("."):
            if debug:
                print(f"\n[DEBUG] Checking subfolder: {entry}")

            for csv_path in entry.glob("*.csv"):
                if any(csv_path.name.startswith(pref) for pref in valid_prefixes):
                    if debug:
                        print(f"[DEBUG] Processing CSV: {csv_path}")

                    try:
                        with open(csv_path, 'r', newline='', encoding='utf-8') as f_in:
                            reader = csv.reader(f_in)
                            rows = list(reader)

                        filtered_rows = [row for row in rows if not any("model:iPhone" in cell for cell in row)]

                        if debug and (len(rows) != len(filtered_rows)):
                            print(f"    [DEBUG] Removing {len(rows) - len(filtered_rows)} rows containing 'model:iPhone'")

                        with open(csv_path, 'w', newline='', encoding='utf-8') as f_out:
                            writer = csv.writer(f_out)
                            writer.writerows(filtered_rows)
                    except Exception as e:
                        print(f"Error processing {csv_path}: {e}")


############################
# 3) aggregate_daily_values
############################

def aggregate_daily_values(root_dir, config, debug=True):
    """
    From each raw CSV:
      - Remove 'sep=' line if present
      - Identify 'startDate'/'value' columns
      - Sum or average per day
      - Write <filename>_daily.csv in a daily_values folder
    """
    mean_prefixes = config.get("aggregation_mean_prefixes", [])
    
    possible_startdate_columns = ["Start Date", "startDate", "StartDate"]
    possible_value_columns     = ["Value", "value"]
    possible_unit_columns      = ["unit", "Unit", "UNIT"]

    root_path = Path(root_dir)
    for entry in root_path.iterdir():
        if entry.is_dir() and not entry.name.startswith("."):
            if debug:
                print(f"\n[DEBUG] Examining subfolder: {entry}")
            
            daily_values_folder = entry / "daily_values"
            daily_values_folder.mkdir(exist_ok=True)
            
            for csv_path in entry.glob("*.csv"):
                if debug:
                    print(f"[DEBUG] Processing CSV: {csv_path}")
                
                do_mean = any(csv_path.name.startswith(pref) for pref in mean_prefixes)
                
                try:
                    with open(csv_path, 'r', newline='', encoding='utf-8') as f_in:
                        all_lines = f_in.readlines()
                    
                    if all_lines and all_lines[0].lower().startswith("sep="):
                        if debug:
                            print("    [DEBUG] Found 'sep=' line. Removing it.")
                        all_lines = all_lines[1:]
                    
                    cleaned_data = "".join(all_lines)
                    f_buffer = io.StringIO(cleaned_data)
                    reader = csv.DictReader(f_buffer)
                    
                    headers = reader.fieldnames
                    if not headers:
                        if debug:
                            print(f"    [WARNING] No headers found; skipping {csv_path.name}")
                        continue

                    found_startdate_col = next((c for c in possible_startdate_columns if c in headers), None)
                    found_value_col = next((c for c in possible_value_columns if c in headers), None)
                    found_unit_col = next((c for c in possible_unit_columns if c in headers), None)

                    if not (found_startdate_col and found_value_col):
                        if debug:
                            print(f"    [WARNING] Missing date/value columns; skip {csv_path.name}")
                        continue
                    
                    daily_data = {}
                    csv_unit = None
                    for row in reader:
                        raw_start = row.get(found_startdate_col, "")
                        day_str = raw_start.split()[0] if raw_start else ""
                        if not day_str: continue

                        try:
                            val = float(row[found_value_col])
                        except (ValueError, TypeError):
                            val = 0.0
                        
                        if found_unit_col and csv_unit is None:
                            csv_unit = (row.get(found_unit_col) or "").strip()
                        
                        if day_str not in daily_data:
                            daily_data[day_str] = {"accum_value": 0.0, "count": 0}
                        
                        daily_data[day_str]["accum_value"] += val
                        daily_data[day_str]["count"] += 1

                    if not daily_data:
                        if debug:
                            print(f"    [DEBUG] No valid data to write for {csv_path.name}")
                        continue

                    new_filename = f"{csv_path.stem}_daily.csv"
                    new_csv_path = daily_values_folder / new_filename
                    
                    if debug:
                        print(f"    [DEBUG] Writing aggregated file: {new_csv_path}")
                    
                    with open(new_csv_path, 'w', newline='', encoding='utf-8') as f_out:
                        writer = csv.writer(f_out)
                        agg_header = "mean_value" if do_mean else "total_value"
                        writer.writerow(["date", agg_header, "unit"])
                        
                        for d in sorted(daily_data.keys()):
                            accum = daily_data[d]["accum_value"]
                            c = daily_data[d]["count"]
                            day_val = (accum / c) if (do_mean and c > 0) else accum
                            out_unit = csv_unit if csv_unit else ""
                            writer.writerow([d, round(day_val, 2), out_unit])
                except Exception as e:
                    print(f"Error aggregating {csv_path}: {e}")


############################
# 4) filter_csvs_by_excel_reference
############################

def filter_csvs_by_excel_reference(root_dir, config, debug=True):
    """
    Read subfolder in col 0, reference date in col 1 from excel_file.
    For each subfolder's daily_values, remove rows < reference date.
    """
    excel_file = config.get("database_file")
    if not excel_file:
        print("Warning: 'database_file' not in config. Skipping excel reference filtering.")
        return

    excel_path = Path(root_dir) / excel_file
    if not excel_path.exists():
        print(f"Error: Excel file not found: {excel_path}")
        return

    if debug:
        print(f"[DEBUG] Reading Excel file: {excel_path}")

    try:
        df_excel = pd.read_excel(excel_path, header=None)
    except Exception as e:
        print(f"Error reading Excel file {excel_path}: {e}")
        return

    for idx, row in df_excel.iterrows():
        subfolder_name = str(row[0]).strip()
        reference_date = row[1]

        if debug:
            print(f"\n[DEBUG] For subfolder '{subfolder_name}', cutoff '{reference_date}'")

        daily_values_path = Path(root_dir) / subfolder_name / "daily_values"
        if not daily_values_path.is_dir():
            if debug:
                print(f"    [WARNING] No daily_values folder for {subfolder_name}, skipping.")
            continue
        
        for csv_path in daily_values_path.glob("*.csv"):
            try:
                df_csv = pd.read_csv(csv_path)
                if 'date' not in df_csv.columns:
                    if debug:
                        print(f"    [WARNING] {csv_path.name} missing 'date' col.")
                    continue

                df_csv['date'] = pd.to_datetime(df_csv['date'], errors='coerce')
                ref_date = pd.to_datetime(reference_date, errors='coerce')

                before_count = len(df_csv)
                df_csv = df_csv[df_csv['date'] >= ref_date]
                after_count = len(df_csv)
                if debug:
                    print(f"    [DEBUG] {csv_path.name}: removed {before_count - after_count} rows.")

                df_csv.to_csv(csv_path, index=False)
            except Exception as e:
                if debug:
                    print(f"    [ERROR] processing {csv_path.name}: {e}")
                continue

    if debug:
        print("[DEBUG] Done filtering daily CSVs by excel reference.")


############################
# 5) organize_csvs_into_apple_watch_and_iphone
############################

def organize_csvs_into_apple_watch_and_iphone(root_dir, config, debug=True):
    """
    Move daily CSVs from 'daily_values' into subfolders 'apple_watch' or 'iphone'
    based on known filename prefixes.
    """
    iphone_prefixes = config.get("iphone_prefixes", [])
    apple_watch_prefixes = config.get("apple_watch_prefixes", [])

    root_path = Path(root_dir)
    for entry in root_path.iterdir():
        if not entry.is_dir() or entry.name.startswith('.'):
            continue

        if debug:
            print(f"\n[DEBUG] Checking subfolder: {entry}")

        daily_values_path = entry / "daily_values"
        if not daily_values_path.is_dir():
            if debug:
                print(f"    [DEBUG] No daily_values in {entry}")
            continue

        aw_path = entry / "apple_watch"
        ip_path = entry / "iphone"
        aw_path.mkdir(exist_ok=True)
        ip_path.mkdir(exist_ok=True)

        for source_file_path in daily_values_path.glob("*.csv"):
            moved = False
            if any(source_file_path.name.startswith(pref) for pref in iphone_prefixes):
                dest_file_path = ip_path / source_file_path.name
                if debug:
                    print(f"    [DEBUG] iPhone => {source_file_path.name}")
                shutil.move(str(source_file_path), str(dest_file_path))
                moved = True
            elif any(source_file_path.name.startswith(pref) for pref in apple_watch_prefixes):
                dest_file_path = aw_path / source_file_path.name
                if debug:
                    print(f"    [DEBUG] AppleWatch => {source_file_path.name}")
                shutil.move(str(source_file_path), str(dest_file_path))
                moved = True
            
            if not moved and debug:
                 print(f"    [DEBUG] No match => keep in daily_values: {source_file_path.name}")

############################
# 6) remove_not_worn_dates
############################

def parse_daily_csv(csv_path):
    date_to_value, rows, headers = {}, [], []
    try:
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            headers = reader.fieldnames or []
            val_col = "total_value" if "total_value" in headers else "mean_value" if "mean_value" in headers else None
            if not val_col: return {}, [], headers

            for row in reader:
                ds = row.get("date", "").strip()
                vs = row.get(val_col, "0").strip()
                if ds:
                    date_to_value[ds] = float(vs) if vs else 0.0
                rows.append(row)
    except Exception as e:
        print(f"Error parsing {csv_path}: {e}")
    return date_to_value, rows, headers

def rewrite_filtered_csv(csv_path, rows, headers, excluded):
    with open(csv_path, 'w', newline='', encoding='utf-8') as f_out:
        writer = csv.DictWriter(f_out, fieldnames=headers)
        writer.writeheader()
        for r in rows:
            if r.get("date", "") not in excluded:
                writer.writerow(r)

def remove_not_worn_dates(root_dir, config, debug=True):
    basal_prefix = config.get("basal_energy_prefix")
    threshold = config.get("basal_energy_not_worn_threshold", 0)

    root_path = Path(root_dir)
    for participant_path in root_path.iterdir():
        if not participant_path.is_dir() or participant_path.name.startswith('.'): continue

        aw_path = participant_path / "apple_watch"
        if not aw_path.is_dir():
            if debug: print(f"[DEBUG] No apple_watch folder in {participant_path}")
            continue

        if debug: print(f"\n[DEBUG] Checking apple_watch in {participant_path}")

        basal_files = list(aw_path.glob(f"{basal_prefix}*_daily.csv"))
        if not basal_files:
            if debug: print("    [WARNING] No BasalEnergyBurned found => skip not-worn logic.")
            continue
        
        basal_path = basal_files[0]
        basal_dict, _, _ = parse_daily_csv(basal_path)
        if not basal_dict:
            if debug: print(f"    [WARNING] Basal CSV is empty or invalid: {basal_path.name}")
            continue

        valid_dates = {datetime.date.fromisoformat(d): v for d, v in basal_dict.items() if d and ' ' not in d}
        if not valid_dates:
            if debug: print("    [WARNING] no valid date strings in basal => skip")
            continue

        min_dt, max_dt = min(valid_dates), max(valid_dates)
        
        excluded_dates = {d.isoformat() for d, v in valid_dates.items() if v < threshold}
        
        all_days_in_range = {min_dt + datetime.timedelta(days=i) for i in range((max_dt - min_dt).days + 1)}
        missing_days = {d.isoformat() for d in all_days_in_range if d not in valid_dates}
        excluded_dates.update(missing_days)

        for cpath in aw_path.glob("*_daily.csv"):
            dtv, rows, hdrs = parse_daily_csv(cpath)
            if not rows or not hdrs: continue
            
            extra_missing = {d for d in dtv if d not in basal_dict}
            current_excluded = excluded_dates.union(extra_missing)

            rewrite_filtered_csv(cpath, rows, hdrs, current_excluded)
            if debug: print(f"    [DEBUG] filtered {len(current_excluded)} not-worn from {cpath.name}")
        
        final_not_worn = sorted(list(excluded_dates))
        out_notworn = aw_path / "apple_watch_not_worn.csv"
        with open(out_notworn, 'w', newline='', encoding='utf-8') as f_out:
            w = csv.writer(f_out)
            w.writerow(["date", "BasalEnergyBurned"])
            for d_ in final_not_worn:
                w.writerow([d_, basal_dict.get(d_, 0.0)])
        if debug: print(f"    [DEBUG] wrote apple_watch_not_worn.csv with {len(final_not_worn)} days.")


############################
# 7) create_7day_values
############################

def find_earliest_basal_date(aw_folder, basal_prefix, debug=True):
    earliest_date = None
    for fname in aw_folder.glob(f"{basal_prefix}*_daily.csv"):
        try:
            df = pd.read_csv(fname)
            if 'date' in df.columns:
                df['date'] = pd.to_datetime(df['date'], errors='coerce')
                min_date_in_file = df['date'].min()
                if pd.notna(min_date_in_file):
                    if earliest_date is None or min_date_in_file.date() < earliest_date:
                        earliest_date = min_date_in_file.date()
        except Exception as e:
            if debug: print(f"    [ERROR] reading {fname}: {e}")
    if debug: print(f"    [DEBUG] earliest basal date in {aw_folder} = {earliest_date}")
    return earliest_date

def load_daily_dict(csv_path):
    if not csv_path.exists(): return {}, None
    df = pd.read_csv(csv_path)
    if 'date' not in df.columns: return {}, None
    val_col = 'mean_value' if 'mean_value' in df.columns else 'total_value' if 'total_value' in df.columns else None
    if not val_col: return {}, None
    unit = df['unit'].iloc[0] if 'unit' in df.columns and len(df) > 0 else None
    
    dd = {}
    for _, row in df.iterrows():
        try:
            dt_ = pd.to_datetime(row['date']).date()
            dd[dt_] = float(row[val_col])
        except (ValueError, TypeError):
            continue
    return dd, unit

def group_7day_consecutive(daily_dict, earliest_dt, analysis_weeks, mode="mean"):
    blocks = {}
    for k in range(1, analysis_weeks + 1):
        start_day_offset = (k - 1) * 7
        end_day_offset = k * 7 - 1
        vals = [daily_dict[earliest_dt + datetime.timedelta(days=offset)] for offset in range(start_day_offset, end_day_offset + 1) if earliest_dt + datetime.timedelta(days=offset) in daily_dict]
        blocks[k] = vals
    return blocks

def compute_stat_for_blocks(blocks, mode="mean"):
    out = {}
    for k, arr in blocks.items():
        if not arr:
            out[k] = "-" if mode in ["mean", "median"] else ("-", "-", "-")
            continue
        if mode == "mean": out[k] = statistics.mean(arr)
        elif mode == "median": out[k] = statistics.median(arr)
        else: 
            mn_, mx_ = min(arr), max(arr)
            sd_ = statistics.pstdev(arr) if len(arr) > 1 else 0.0
            out[k] = (mn_, mx_, sd_)
    return out

def process_device_subfolder(dev_path, earliest_dt, subfolder_path, analysis_weeks, mode="mean"):
    weekly_base = subfolder_path / "weekly_value" / dev_path.name
    weekly_base.mkdir(parents=True, exist_ok=True)

    for cpath in dev_path.glob("*_daily.csv"):
        daily_dict, unit = load_daily_dict(cpath)
        if not daily_dict: continue

        blocks = group_7day_consecutive(daily_dict, earliest_dt, analysis_weeks, mode=mode)
        stats = compute_stat_for_blocks(blocks, mode=mode)
        
        outname = f"{cpath.stem}_{mode}_7day.csv"
        outpath = weekly_base / outname
        with open(outpath, 'w', newline='', encoding='utf-8') as f_out:
            w = csv.writer(f_out)
            if mode in ["mean", "median"]:
                hdr = ["7_day_block", f"{mode}_value", "unit"] if unit else ["7_day_block", f"{mode}_value"]
                w.writerow(hdr)
                for k_, val_ in sorted(stats.items()):
                    w.writerow([k_, val_, unit] if unit else [k_, val_])
            else: # range
                hdr = ["7_day_block", "min_value", "max_value", "std_value", "unit"] if unit else ["7_day_block", "min_value", "max_value", "std_value"]
                w.writerow(hdr)
                for k_, (mn_, mx_, sd_) in sorted(stats.items()):
                    w.writerow([k_, mn_, mx_, sd_, unit] if unit else [k_, mn_, mx_, sd_])

def create_7day_values(root_dir, config, debug=True):
    basal_prefix = config.get("basal_energy_prefix")
    analysis_weeks = config.get("analysis_weeks", 12)

    root_path = Path(root_dir)
    for part_path in root_path.iterdir():
        if not part_path.is_dir() or part_path.name.startswith('.'): continue
        aw_path = part_path / "apple_watch"
        if not aw_path.is_dir(): continue
        if debug: print(f"\n[DEBUG] create_7day_values for {part_path.name}")

        earliest = find_earliest_basal_date(aw_path, basal_prefix, debug=debug)
        if not earliest:
            if debug: print(f"    [DEBUG] no earliest basal => skip.")
            continue

        for m in ["mean", "median", "range"]:
            process_device_subfolder(aw_path, earliest, part_path, analysis_weeks, mode=m)
            ip_path = part_path / "iphone"
            if ip_path.is_dir():
                process_device_subfolder(ip_path, earliest, part_path, analysis_weeks, mode=m)

############################
# 8) collect_weekly_data
############################

def collect_weekly_data(root_dir, config, debug=True):
    metric_map = config.get("metric_map", {})
    analysis_weeks = config.get("analysis_weeks", 12)

    root_path = Path(root_dir)

    for mode in ["mean", "median", "range"]:
        all_data = {}
        all_pairs = set()

        for part_path in root_path.iterdir():
            if not part_path.is_dir() or part_path.name.startswith('.'): continue
            
            wv_path = part_path / "weekly_value"
            if not wv_path.is_dir(): continue

            participant_map = {}
            for device in ["apple_watch", "iphone"]:
                dvp = wv_path / device
                if not dvp.is_dir(): continue
                if debug: print(f"[DEBUG] gather {mode} in {part_path.name}/{device}")

                for fpath in dvp.glob(f"*_{mode}_7day.csv"):
                    matched = next((mk for mk in metric_map if fpath.name.startswith(mk)), None)
                    if not matched: continue
                    
                    df = pd.read_csv(fpath)
                    if "7_day_block" not in df.columns: continue

                    for _, row in df.iterrows():
                        try:
                            blk_i = int(row["7_day_block"])
                            if blk_i > analysis_weeks: continue

                            if mode in ["mean", "median"]:
                                val = row.get(f"{mode}_value")
                                participant_map[(matched, blk_i)] = val if pd.notna(val) else 0
                            else: # range
                                participant_map[(matched, blk_i)] = (row.get("min_value", 0), row.get("max_value", 0), row.get("std_value", 0))
                            all_pairs.add((matched, blk_i))
                        except (ValueError, TypeError):
                            continue
            all_data[part_path.name] = participant_map

        spairs = sorted(list(all_pairs), key=lambda x: (x[0], x[1]))
        if mode in ["mean", "median"]:
            cols = ["subfolder"] + [f"{metric_map.get(p_, p_)}(W{b_})" for p_, b_ in spairs]
            rows = [{"subfolder": p, **{f"{metric_map.get(p_, p_)}(W{b_})": all_data[p].get((p_,b_), 0) for p_,b_ in spairs}} for p in all_data]
            df_final = pd.DataFrame(rows, columns=cols)
        else: # range
            cols = ["subfolder"]
            for p_, b_ in spairs:
                short = metric_map.get(p_, p_)
                cols.extend([f"{short}(W{b_})_min", f"{short}(W{b_})_max", f"{short}(W{b_})_std"])
            
            rows = []
            for participant, mm in all_data.items():
                rd = {"subfolder": participant}
                for p_, b_ in spairs:
                    vals = mm.get((p_,b_), (0,0,0))
                    short = metric_map.get(p_, p_)
                    rd[f"{short}(W{b_})_min"] = vals[0]
                    rd[f"{short}(W{b_})_max"] = vals[1]
                    rd[f"{short}(W{b_})_std"] = vals[2]
                rows.append(rd)
            df_final = pd.DataFrame(rows, columns=cols)

        if not df_final.empty:
            ofile = f"weekly_summary_{mode}.xlsx"
            outp = root_path / ofile
            df_final.to_excel(outp, index=False)
            if debug: print(f"[DEBUG] Wrote weekly summary to {outp}")


############################
# 9) create_device_worn_summary
############################

def create_device_worn_summary(root_dir, config, debug=True):
    step_threshold = config.get("device_worn_summary_step_threshold", 100)
    period_days = config.get("device_worn_summary_period_days", 90)
    basal_prefix = config.get("basal_energy_prefix")

    results = []
    root_path = Path(root_dir)

    for ppath in root_path.iterdir():
        if not ppath.is_dir() or ppath.name.startswith('.'): continue

        aw_path = ppath / "apple_watch"
        if not aw_path.is_dir(): continue

        earliest_dt = find_earliest_basal_date(aw_path, basal_prefix, debug=False)
        if not earliest_dt: continue

        last_dt = earliest_dt + datetime.timedelta(days=period_days - 1)
        
        aw_steps, _ = load_daily_dict(next(aw_path.glob("HKQuantityTypeIdentifierStepCount*_daily.csv"), Path()))
        ip_steps, _ = load_daily_dict(next((ppath / "iphone").glob("HKQuantityTypeIdentifierStepCount*_daily.csv"), Path()))
        aw_basal, _ = load_daily_dict(next(aw_path.glob(f"{basal_prefix}*_daily.csv"), Path()))
        
        watch_not_worn, phone_not_worn, sum_watch_hours, sum_phone_hours = 0, 0, 0.0, 0.0
        
        for day_ in (earliest_dt + datetime.timedelta(days=i) for i in range(period_days)):
            if aw_steps.get(day_, 0.0) < step_threshold: watch_not_worn += 1
            if ip_steps.get(day_, 0.0) < step_threshold: phone_not_worn += 1

            wbas = aw_basal.get(day_, 0.0)
            watch_hrs = min(24.0 * (wbas / 1600.0), 24.0) if wbas > 0 else 0.0
            sum_watch_hours += watch_hrs
            sum_phone_hours += 24.0 if ip_steps.get(day_, 0.0) >= step_threshold else 0.0

        results.append({
            "subfolder": ppath.name,
            "watch_not_worn_days": watch_not_worn,
            "watch_not_worn_percent": round(100.0 * watch_not_worn / period_days, 2),
            "phone_not_worn_days": phone_not_worn,
            "phone_not_worn_percent": round(100.0 * phone_not_worn / period_days, 2),
            "watch_mean_hours": round(sum_watch_hours / period_days, 2),
            "phone_mean_hours": round(sum_phone_hours / period_days, 2)
        })

    df_out = pd.DataFrame(results)
    if not df_out.empty:
        outpath = root_path / "device_worn_summary.xlsx"
        df_out.to_excel(outpath, index=False)
        if debug: print(f"[DEBUG] Wrote device usage summary => {outpath}")


############################
# MASTER RUN
############################

def run_all(config_path='config.json'):
    config = load_config(config_path)
    if not config: return

    root_dir = config.get("data_directory")
    if not root_dir or not Path(root_dir).is_dir():
        print(f"Error: 'data_directory' not found or is not a valid directory in config.")
        return
        
    debug = config.get("debug", False)
    
    steps = {
        "1": filter_csv_files_in_subfolders,
        "2": clean_csv_files,
        "3": aggregate_daily_values,
        "4": filter_csvs_by_excel_reference,
        "5": organize_csvs_into_apple_watch_and_iphone,
        "6": remove_not_worn_dates,
        "7": create_7day_values,
        "8": collect_weekly_data,
        "9": create_device_worn_summary,
    }

    for step, func in steps.items():
        print(f"\nStep {step}: {func.__name__}...")
        func(root_dir, config, debug)

    print("\n\nPipeline finished.")

if __name__ == "__main__":
    script_dir = Path(__file__).parent
    run_all(script_dir / 'config.json')