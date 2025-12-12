#!/usr/bin/env python3

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import argparse
import sys
import warnings

def parse_bandwidth_csv(filepath, mode, output_path):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            df = pd.read_csv(filepath, header=[0, 1], skipinitialspace=True)
    except pd.errors.EmptyDataError:
        print("Error: CSV file contains no data.")
        sys.exit(1)
    except Exception as e:
        print(f"Error parsing CSV: {e}")
        sys.exit(1)

    cols = df.columns.to_list()

    if 'RDT' in cols[0][1] and 'Time' in cols[1][1]:
        cols[0] = ('Info', 'RDT')
        cols[1] = ('Info', 'Time')
    else:
        print("Error: CSV header does not match expected format.")
        sys.exit(1)

    df.columns = pd.MultiIndex.from_tuples(cols)

    try:
        df['rdt'] = df[('Info', 'RDT')] 
        df = df.set_index(('Info', 'Time'))
        df = df.drop('Info', axis=1, level=0)
        df = df.dropna(axis=0, how='all')
    except Exception as e:
        print(f"Error processing rdt: {e}")
        sys.exit(1)

    if df.empty:
        print("Error: No valid data after cleaning.")
        sys.exit(1)

    sockets = sorted([s for s in df.columns.get_level_values(0).unique() if s.startswith('SKT')])
    if not sockets:
        print("Error: No 'SKT' socket columns found in CSV.")
        sys.exit(1)

    plt.figure(figsize=(16, 10))
    print(f"Sockets detected: {', '.join(sockets)}")
    print(f"Mode: {mode}")

    type_colors = {'DRAM': 'tab:red', 'CXL': 'tab:green'}
    type_styles = {'Read': '-', 'Write': '-.', 'Total': '--'}
    socket_colors = {skt: plt.cm.tab10(i % 10) for i, skt in enumerate(sockets)}

    all_skt_data = {}

    for skt in sockets:
        skt_df = df[skt]
        plot_data = pd.DataFrame(index=skt_df.index)

        def to_numeric_safe(col_name):
            if col_name in skt_df.columns:
                return pd.to_numeric(skt_df[col_name].astype(str).str.strip(), errors='coerce').fillna(0)
            return pd.Series(0, index=plot_data.index)

        plot_data['DRAM_Read'] = to_numeric_safe('Mem Read (MB/s)')
        plot_data['DRAM_Write'] = to_numeric_safe('Mem Write (MB/s)')

        cxl_cols = [c for c in skt_df.columns if c.startswith('CXL.')]
        cxl_read_cols = [c for c in cxl_cols if 'Read' in c or 'dv->hst' in c]
        cxl_write_cols = [c for c in cxl_cols if 'Write' in c or 'hst->dv' in c]

        plot_data['CXL_Read'] = skt_df[cxl_read_cols].apply(lambda x: pd.to_numeric(x.astype(str).str.strip(), errors='coerce')).sum(axis=1).fillna(0) if cxl_read_cols else 0
        plot_data['CXL_Write'] = skt_df[cxl_write_cols].apply(lambda x: pd.to_numeric(x.astype(str).str.strip(), errors='coerce')).sum(axis=1).fillna(0) if cxl_write_cols else 0

        all_skt_data[skt] = plot_data

    time_index = pd.to_datetime(df.index, format="%H:%M:%S.%f")
    time_seconds = (time_index - time_index[0]).total_seconds()
    socket_totals = {}
    socket_dram_totals = {}
    cxl_series_map = {}
    for skt in sockets:
        data = all_skt_data[skt]
        dram_total = data[['DRAM_Read', 'DRAM_Write']].sum(axis=1)
        cxl_series = data['CXL_Read'] + data['CXL_Write']
        socket_dram_totals[skt] = dram_total
        cxl_series_map[skt] = cxl_series
        socket_totals[skt] = dram_total.add(cxl_series, fill_value=0)
    combined_total = None
    for total_series in socket_dram_totals.values():
        combined_total = total_series if combined_total is None else combined_total.add(total_series, fill_value=0)
    cxl_total_combined = None
    for series in cxl_series_map.values():
        if series.sum() == 0:
            continue
        cxl_total_combined = series if cxl_total_combined is None else cxl_total_combined.add(series, fill_value=0)
    if cxl_total_combined is not None:
        combined_total = cxl_total_combined if combined_total is None else combined_total.add(cxl_total_combined, fill_value=0)
    for skt in sockets:
        data = all_skt_data[skt]

        if mode == 'total':
            plt.plot(time_seconds, socket_dram_totals[skt].values, label=f'{skt} Bandwidth', color=socket_colors[skt], linestyle=type_styles['Total'], linewidth=1.5)
        else:
            plt.plot(time_seconds, data['DRAM_Read'], label=f'{skt} DRAM Read', color=type_colors['DRAM'], linestyle=type_styles['Read'])
            plt.plot(time_seconds, data['DRAM_Write'], label=f'{skt} DRAM Write', color=type_colors['DRAM'], linestyle=type_styles['Write'])
            if data['CXL_Read'].sum() + data['CXL_Write'].sum() > 0:
                plt.plot(time_seconds, data['CXL_Read'], label=f'{skt} CXL Read', color=type_colors['CXL'], linestyle=type_styles['Read'])
                plt.plot(time_seconds, data['CXL_Write'], label=f'{skt} CXL Write', color=type_colors['CXL'], linestyle=type_styles['Write'])

    if cxl_total_combined is not None and not cxl_total_combined.empty:
        plt.plot(time_seconds, cxl_total_combined.values, label='CXL Bandwidth', color=type_colors['CXL'], linestyle=type_styles['Total'], linewidth=2)
    if combined_total is not None and not combined_total.empty:
        plt.plot(time_seconds, combined_total.values, label='Total Bandwidth', color='tab:blue', linewidth=2.5, linestyle='solid')
    plt.title("Memory Bandwidth per Socket")
    plt.xlabel("run time (s)")
    plt.ylabel("Bandwidth (MB/s)")
    plt.legend(loc='upper left', bbox_to_anchor=(1, 1), fontsize='small')

    plt.grid(True, linestyle='solid', alpha=0.6)

    ax = plt.gca()
    # ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M:%S'))
    ax.xaxis.set_major_locator(plt.MaxNLocator(30))
    ax.xaxis.set_minor_locator(plt.MaxNLocator(50))
    plt.xticks(rotation=30, ha='right')

    plt.tight_layout(rect=[0, 0, 0.85, 1])
    plt.show()
    plt.savefig(f"{output_path}")

def main():
    parser = argparse.ArgumentParser(description="Visualize pcm-memory.x CSV bandwidth data.", formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument('-f', '--file', required=True, help="Input CSV file path")
    parser.add_argument('-m', '--mode', choices=['rw', 'total'], default='rw', help="Chart mode: rw - read/write; total - total bandwidth")
    parser.add_argument('-o', '--output', required=True, help="Output image file path")
    args = parser.parse_args()
    parse_bandwidth_csv(args.file, args.mode,args.output)

if __name__ == "__main__":
    main()