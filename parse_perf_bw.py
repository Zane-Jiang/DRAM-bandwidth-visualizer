#!/usr/bin/env python3
import argparse
import matplotlib.pyplot as plt

def parse_args():
    parser = argparse.ArgumentParser(
        description="Parse perf stat output (cas_count_read/write) and plot DRAM bandwidth."
    )
    parser.add_argument(
        "-i", "--input", required=True, help="Input perf output file path"
    )
    parser.add_argument(
        "-o", "--output", required=True, help="Output image file path (e.g. dram_bw.png)"
    )
    return parser.parse_args()

def parse_value(v):
    if v == "<not":
        return 0.0
    try:
        return float(v.replace(",", ""))
    except ValueError:
        return 0.0

def main():
    args = parse_args()

    timestamps = []
    bw_write = []
    bw_read = []

    with open(args.input, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                continue
            
            parts = line.split()
            if len(parts) < 3:
                continue

            timestamp = float(parts[0])
            val_raw = parts[1]


            if "cas_count_write" in line:
                bw = parse_value(val_raw)
                timestamps.append(timestamp)
                bw_write.append(bw)

            elif "cas_count_read" in line:
                bw = parse_value(val_raw)
                bw_read.append(bw)

    n = min(len(bw_write), len(bw_read))
    timestamps = timestamps[:n]
    bw_write = bw_write[:n]
    bw_read = bw_read[:n]

    bw_total = [bw_write[i] + bw_read[i] for i in range(n)]

    plt.figure(figsize=(10, 6))

    plt.plot(timestamps, bw_write, marker="o", label="Write Bandwidth (MB/s)")
    plt.plot(timestamps, bw_read, marker="s", label="Read Bandwidth (MB/s)")
    plt.plot(timestamps, bw_total, marker="x", label="Total Bandwidth (MB/s)")

    plt.xlabel("Time (s)")
    plt.ylabel("Bandwidth (MB/s)")
    plt.title("DRAM Bandwidth Over Time (Parsed from perf stat)")
    plt.grid(True)
    plt.legend()
    plt.tight_layout()

    plt.savefig(args.output)
    print(f"file save to : {args.output}")

if __name__ == "__main__":
    main()
