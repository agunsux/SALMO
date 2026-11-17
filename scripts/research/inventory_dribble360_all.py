import os
import hashlib
import json
import time
from pathlib import Path

def compute_sha256(filepath, max_bytes=None):
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        if max_bytes is None:
            while chunk := f.read(65536):
                h.update(chunk)
        else:
            read_so_far = 0
            while chunk := f.read(min(65536, max_bytes - read_so_far)):
                h.update(chunk)
                read_so_far += len(chunk)
                if read_so_far >= max_bytes:
                    break
    return h.hexdigest()

def count_lines(filepath):
    count = 0
    with open(filepath, "rb") as f:
        for _ in f:
            count += 1
    return count

def audit_locations():
    locations = [
        ("HandicapLab_harvest", r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\harvest\dribble360"),
        ("HandicapLab_research_harvest", r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360\harvest"),
        ("HandicapLab_research_root", r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\research\dribble360"),
        ("HandicapLab_cache", r"C:\Users\RYZEN\.antigravity-ide\HandicapLab\data\cache"),
        ("SALMO_research_raw_dribble", r"C:\Users\RYZEN\.antigravity-ide\SALMO\research\raw_dribble"),
        ("SALMO_research_warehouse", r"C:\Users\RYZEN\.antigravity-ide\SALMO\research\warehouse"),
        ("SALMO_research_mappings", r"C:\Users\RYZEN\.antigravity-ide\SALMO\research\mappings"),
        ("SALMO_research_features", r"C:\Users\RYZEN\.antigravity-ide\SALMO\research\features"),
        ("SALMO_archive", r"C:\Users\RYZEN\.antigravity-ide\SALMO\data\dribble360_archive"),
        ("Drive_D_vault_20261013", r"D:\SALMO_Backups\dribble360_vault_20261013"),
    ]

    results = []
    print("=== STARTING FORENSIC INVENTORY OF DRIBBLE360 ARTIFACTS ===")

    for label, loc in locations:
        p = Path(loc)
        if not p.exists():
            print(f"[{label}] Does not exist: {loc}")
            continue

        file_count = 0
        total_bytes = 0
        for item in p.rglob("*"):
            if item.is_file():
                file_count += 1
                size = item.stat().st_size
                total_bytes += size
                mtime = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(item.stat().st_mtime))
                ext = item.suffix.lower()

                # Basic entity counting for jsonl/csv/parquet
                line_cnt = None
                if ext in [".jsonl", ".csv"] and size < 100 * 1024 * 1024:
                    try:
                        line_cnt = count_lines(item)
                    except Exception:
                        pass

                sha256_val = None
                # Compute hash for files < 150 MB
                if size < 150 * 1024 * 1024:
                    sha256_val = compute_sha256(item)

                results.append({
                    "location_label": label,
                    "rel_path": str(item.relative_to(p)),
                    "full_path": str(item),
                    "size_bytes": size,
                    "mtime_utc": mtime,
                    "records_count": line_cnt,
                    "sha256": sha256_val
                })
        print(f"[{label}] Found {file_count} files, {total_bytes:,} bytes.")

    out_file = r"C:\Users\RYZEN\.antigravity-ide\SALMO\scripts\research\dribble360_forensic_inventory.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nInventory saved to {out_file} ({len(results)} total files cataloged).")

if __name__ == "__main__":
    audit_locations()
