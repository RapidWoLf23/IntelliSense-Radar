import csv, sys

def metrics(y_true, y_pred, duration_hr):
    tp = sum(t == 1 and p == 1 for t, p in zip(y_true, y_pred))
    fp = sum(t == 0 and p == 1 for t, p in zip(y_true, y_pred))
    fn = sum(t == 1 and p == 0 for t, p in zip(y_true, y_pred))
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec  = tp / (tp + fn) if (tp + fn) else 0.0
    f1   = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
    fa_h = fp / duration_hr if duration_hr > 0 else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4),
            "f1": round(f1, 4), "false_alarms_per_hr": round(fa_h, 2)}

def main(csv_path: str):
    rows = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    if len(rows) < 2:
        print("Not enough rows.")
        return
    dur_hr = (float(rows[-1]["pc_ts"]) - float(rows[0]["pc_ts"])) / 3600.0
    y_true  = [0 if r["gt_label"] == "EMPTY" else 1 for r in rows]
    y_fixed = [int(r["fixed_present"]) for r in rows]
    y_apce  = [1 if r["apce_state"] == "PRESENT" else 0 for r in rows]

    print(f"File: {csv_path} | Frames: {len(rows)} | Duration: {dur_hr*60:.2f} min")
    print("Fixed-Threshold:", metrics(y_true, y_fixed, dur_hr))
    print("Adaptive (APCE):", metrics(y_true, y_apce, dur_hr))

if __name__ == "__main__":
    main(sys.argv[1])
