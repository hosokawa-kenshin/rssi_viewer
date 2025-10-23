#!/usr/bin/env python3
"""
RSSI データ分析ツール
SQLiteデータベースから特定のUUIDのRSSIデータを抽出し、CSV化してグラフ表示する
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.widgets import Slider, Button, CheckButtons, RadioButtons
import seaborn as sns
from datetime import datetime
import argparse
import os
import sys
import numpy as np

# インタラクティブなバックエンドを設定
plt.switch_backend('TkAgg')  # または 'Qt5Agg'
plt.ion()  # インタラクティブモードを有効化

# 日本語フォント設定
plt.rcParams['font.family'] = 'DejaVu Sans'
sns.set_style("whitegrid")

class RSSIAnalyzer:
    def __init__(self, db_path):
        """
        RSSIAnalyzer初期化

        Args:
            db_path (str): SQLiteデータベースのパス
        """
        self.db_path = db_path
        if not os.path.exists(db_path):
            raise FileNotFoundError(f"データベースファイルが見つかりません: {db_path}")

    def get_available_uuids(self, limit=20):
        """
        利用可能なBeacon UUIDのリストを取得（DescriptionとともにBeaconテーブルから）

        Args:
            limit (int): 取得する最大数

        Returns:
            list: (UUID, Description) のタプルのリスト
        """
        conn = sqlite3.connect(self.db_path)

        # まずBeaconテーブルからUUIDとDescriptionを取得
        query = f"""
        SELECT DISTINCT b.UUID, b.Description
        FROM Beacon b
        WHERE b.UUID IN (SELECT DISTINCT BeaconUUID FROM Signal)
        ORDER BY b.Description, b.UUID
        LIMIT {limit};
        """

        cursor = conn.execute(query)
        beacon_data = cursor.fetchall()

        # Beaconテーブルにないが、Signalテーブルにあるデータも取得
        if beacon_data:
            existing_uuids = [row[0] for row in beacon_data]
            placeholder = ','.join(['?' for _ in existing_uuids])
            orphan_query = f"""
            SELECT DISTINCT BeaconUUID, 'Unknown Description' as Description
            FROM Signal
            WHERE BeaconUUID NOT IN ({placeholder})
            ORDER BY BeaconUUID
            LIMIT {limit - len(beacon_data)};
            """
            cursor = conn.execute(orphan_query, existing_uuids)
            orphan_data = cursor.fetchall()
            beacon_data.extend(orphan_data)
        else:
            # Beaconテーブルにデータがない場合、Signalテーブルから直接取得
            fallback_query = f"""
            SELECT DISTINCT BeaconUUID, 'No Description Available' as Description
            FROM Signal
            ORDER BY BeaconUUID
            LIMIT {limit};
            """
            cursor = conn.execute(fallback_query)
            beacon_data = cursor.fetchall()

        conn.close()
        return beacon_data

    def get_available_mediators(self, limit=50):
        """
        利用可能なMediator UIDのリストを取得

        Args:
            limit (int): 取得する最大数

        Returns:
            list: Mediator UID のリスト
        """
        conn = sqlite3.connect(self.db_path)
        query = f"SELECT DISTINCT MediatorUID FROM Signal LIMIT {limit};"
        cursor = conn.execute(query)
        mediators = [row[0] for row in cursor.fetchall()]
        conn.close()
        return mediators

    def get_mediators_for_uuid(self, uuid):
        """
        指定されたUUIDで利用可能なMediator UIDのリストを取得

        Args:
            uuid (str): Beacon UUID

        Returns:
            list: Mediator UID のリスト
        """
        conn = sqlite3.connect(self.db_path)
        query = "SELECT DISTINCT MediatorUID FROM Signal WHERE BeaconUUID = ?;"
        cursor = conn.execute(query, [uuid])
        mediators = [row[0] for row in cursor.fetchall()]
        conn.close()
        return mediators

    def extract_rssi_data(self, uuid, start_date=None, end_date=None, mediator_uid=None):
        """
        指定されたUUIDのRSSIデータを抽出

        Args:
            uuid (str): Beacon UUID
            start_date (str): 開始日時 (YYYY-MM-DD HH:MM:SS形式、省略可能)
            end_date (str): 終了日時 (YYYY-MM-DD HH:MM:SS形式、省略可能)
            mediator_uid (str or list): Mediator UID（省略可能、リストで複数指定可能）

        Returns:
            pandas.DataFrame: RSSIデータ
        """
        conn = sqlite3.connect(self.db_path)

        # ベースクエリ
        base_query = """
        SELECT
            BeaconUUID,
            MediatorUID,
            RSSI,
            Timestamp
        FROM Signal
        WHERE BeaconUUID = ?
        """

        params = [uuid]

        # メディエーター条件を追加
        if mediator_uid:
            if isinstance(mediator_uid, list):
                # 複数のメディエーターを指定
                placeholders = ','.join(['?' for _ in mediator_uid])
                base_query += f" AND MediatorUID IN ({placeholders})"
                params.extend(mediator_uid)
            else:
                # 単一のメディエーターを指定
                base_query += " AND MediatorUID = ?"
                params.append(mediator_uid)

        if start_date:
            base_query += " AND Timestamp >= ?"
            params.append(start_date)

        if end_date:
            base_query += " AND Timestamp <= ?"
            params.append(end_date)

        base_query += " ORDER BY Timestamp ASC"

        # データフレームとして読み込み
        df = pd.read_sql_query(base_query, conn, params=params)
        conn.close()

        if df.empty:
            print(f"警告: UUID {uuid} のデータが見つかりませんでした。")
            return df

        # Timestampをdatetime型に変換
        df['Timestamp'] = pd.to_datetime(df['Timestamp'])

        print(f"抽出されたデータ数: {len(df)} 件")
        print(f"期間: {df['Timestamp'].min()} ～ {df['Timestamp'].max()}")
        print(f"RSSI範囲: {df['RSSI'].min()} ～ {df['RSSI'].max()} dBm")

        return df

    def save_to_csv(self, df, output_path):
        """
        データフレームをCSVファイルに保存

        Args:
            df (pandas.DataFrame): 保存するデータ
            output_path (str): 出力ファイルパス
        """
        df.to_csv(output_path, index=False, encoding='utf-8')
        print(f"CSVファイルを保存しました: {output_path}")

    def plot_rssi_timeline(self, df, uuid, output_path=None, show_mediators=True):
        """
        RSSIの時系列グラフを作成

        Args:
            df (pandas.DataFrame): RSSIデータ
            uuid (str): Beacon UUID
            output_path (str): グラフ保存パス（省略時は表示のみ）
            show_mediators (bool): メディエーターごとに色分けするかどうか
        """
        if df.empty:
            print("グラフ化するデータがありません。")
            return

        plt.figure(figsize=(15, 8))

        if show_mediators and 'MediatorUID' in df.columns:
            mediators = df['MediatorUID'].unique()
            colors = plt.cm.Set3(range(len(mediators)))

            for i, mediator in enumerate(mediators):
                mediator_data = df[df['MediatorUID'] == mediator]
                plt.plot(mediator_data['Timestamp'], mediator_data['RSSI'],
                        'o-', label=f'Mediator: {mediator}',
                        color=colors[i], alpha=0.7, markersize=3)
        else:
            plt.plot(df['Timestamp'], df['RSSI'], 'o-', alpha=0.7, markersize=2)

        plt.title(f'RSSI Timeline for UUID: {uuid}', fontsize=16, fontweight='bold')
        plt.xlabel('Time', fontsize=12)
        plt.ylabel('RSSI (dBm)', fontsize=12)
        plt.grid(True, alpha=0.3)

        # 時間軸のフォーマット調整
        plt.xticks(rotation=45)

        if show_mediators and 'MediatorUID' in df.columns and len(mediators) > 1:
            plt.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            print(f"グラフを保存しました: {output_path}")
        else:
            plt.show()

    def plot_interactive_rssi_timeline(self, df, uuid):
        """
        インタラクティブなRSSI時系列グラフを作成

        Args:
            df (pandas.DataFrame): RSSIデータ
            uuid (str): Beacon UUID
        """
        if df.empty:
            print("グラフ化するデータがありません。")
            return

        # メディエーター情報を取得
        mediators = df['MediatorUID'].unique() if 'MediatorUID' in df.columns else []

        # メインの図を作成
        self.fig, self.ax = plt.subplots(figsize=(14, 8))
        plt.subplots_adjust(bottom=0.3, right=0.75)

        # データを保存（後で使用）
        self.df = df
        self.uuid = uuid
        self.mediators = mediators
        self.colors = plt.cm.Set3(range(len(mediators)))

        # 時間軸の範囲管理
        self.time_min = df['Timestamp'].min()
        self.time_max = df['Timestamp'].max()
        self.total_duration = self.time_max - self.time_min

        # 現在の表示範囲（初期値は全範囲）
        self.current_start = self.time_min
        self.current_end = self.time_max
        self.current_duration = self.total_duration

        # 初期プロット
        self.lines = {}
        self.plot_data()

        # ウィジェットエリアの設定
        self.setup_widgets()

        # グラフの設定
        self.ax.set_title(f'Interactive RSSI Timeline for UUID: {uuid}', fontsize=14, fontweight='bold')
        self.ax.set_xlabel('Time', fontsize=12)
        self.ax.set_ylabel('RSSI (dBm)', fontsize=12)
        self.ax.grid(True, alpha=0.3)

        plt.show()

        # イベントループを維持
        input("グラフを閉じるには Enter キーを押してください...")

    def plot_data(self):
        """データをプロット"""
        # 既存の線をクリア
        for line in self.lines.values():
            line.remove()
        self.lines.clear()

        # フィルタされたデータを取得
        filtered_df = self.get_filtered_data()

        if filtered_df.empty:
            return

        # メディエーターごとにプロット
        for i, mediator in enumerate(self.mediators):
            if getattr(self, f'show_{mediator}', True):  # チェックボックスの状態
                mediator_data = filtered_df[filtered_df['MediatorUID'] == mediator]
                if not mediator_data.empty:
                    marker_style = getattr(self, 'marker_style', 'o-')
                    alpha = getattr(self, 'alpha_val', 0.7)
                    line_width = getattr(self, 'line_width', 1.0)
                    marker_size = getattr(self, 'marker_size', 3)

                    line, = self.ax.plot(mediator_data['Timestamp'], mediator_data['RSSI'],
                                       marker_style, label=f'Mediator: {mediator}',
                                       color=self.colors[i], alpha=alpha,
                                       linewidth=line_width, markersize=marker_size)
                    self.lines[mediator] = line

        # 凡例を更新
        if self.lines:
            self.ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left')

        # 軸の範囲を調整
        self.update_axis_limits(filtered_df)

        # 再描画
        self.fig.canvas.draw()

    def get_filtered_data(self):
        """スライダーの値に基づいてデータをフィルタ"""
        filtered_df = self.df.copy()

        # RSSI範囲でフィルタ
        if hasattr(self, 'rssi_range_slider'):
            rssi_min = self.rssi_range_slider.val
            rssi_max = rssi_min + getattr(self, 'rssi_range_width', 20)
            filtered_df = filtered_df[
                (filtered_df['RSSI'] >= rssi_min) &
                (filtered_df['RSSI'] <= rssi_max)
            ]

        # 時間範囲でフィルタ（新しい時間軸制御）
        filtered_df = filtered_df[
            (filtered_df['Timestamp'] >= self.current_start) &
            (filtered_df['Timestamp'] <= self.current_end)
        ]

        return filtered_df

    def update_time_window(self):
        """時間ウィンドウのスライダー値に基づいて表示範囲を更新"""
        if not hasattr(self, 'time_position_slider') or not hasattr(self, 'time_zoom_slider'):
            return

        # ズームレベル（0.01 = 1%, 1.0 = 100%）
        zoom_level = self.time_zoom_slider.val

        # 表示する期間の長さを計算
        display_duration = self.total_duration * zoom_level

        # 位置（0.0 = 開始, 1.0 = 終了）
        position = self.time_position_slider.val

        # 表示開始時刻を計算
        max_start_offset = self.total_duration - display_duration
        start_offset = max_start_offset * position

        self.current_start = self.time_min + start_offset
        self.current_end = self.current_start + display_duration
        self.current_duration = display_duration

    def update_axis_limits(self, df):
        """軸の範囲を更新"""
        # X軸の範囲を現在の時間ウィンドウに基づいて設定
        padding = self.current_duration * 0.02
        self.ax.set_xlim(self.current_start - padding, self.current_end + padding)

        # Y軸の範囲
        if not df.empty:
            rssi_range = df['RSSI'].max() - df['RSSI'].min()
            if rssi_range > 0:
                self.ax.set_ylim(df['RSSI'].min() - rssi_range * 0.1,
                                df['RSSI'].max() + rssi_range * 0.1)

        # 時間軸のフォーマットを動的に調整
        self.update_time_axis_format()

    def update_time_axis_format(self):
        """現在の時間範囲に応じて時間軸のフォーマットを調整"""
        # データの期間に応じて時間軸のフォーマットを調整
        if self.current_duration.days > 365:  # 1年以上
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
            self.ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
        elif self.current_duration.days > 60:  # 2ヶ月以上
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
            self.ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        elif self.current_duration.days > 7:  # 1週間以上
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d'))
            self.ax.xaxis.set_major_locator(mdates.DayLocator())
        elif self.current_duration.days > 1:  # 1日以上
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%m/%d\n%H:%M'))
            self.ax.xaxis.set_major_locator(mdates.HourLocator(interval=6))
        elif self.current_duration.seconds > 3600:  # 1時間以上
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            self.ax.xaxis.set_major_locator(mdates.HourLocator())
        else:  # 1時間未満
            self.ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M:%S'))
            self.ax.xaxis.set_major_locator(mdates.MinuteLocator(interval=10))

    def setup_widgets(self):
        """ウィジェットを設定"""
        # RSSIレンジスライダー
        ax_rssi = plt.axes([0.1, 0.15, 0.3, 0.03])
        rssi_min = self.df['RSSI'].min()
        rssi_max = self.df['RSSI'].max() - 20
        self.rssi_range_slider = Slider(ax_rssi, 'RSSI Min', rssi_min, rssi_max,
                                       valinit=rssi_min, valfmt='%d dBm')
        self.rssi_range_slider.on_changed(self.update_plot)

        # RSSI範囲幅スライダー
        ax_rssi_width = plt.axes([0.45, 0.15, 0.2, 0.03])
        self.rssi_width_slider = Slider(ax_rssi_width, 'RSSI Width', 5, 50,
                                       valinit=20, valfmt='%d dBm')
        self.rssi_width_slider.on_changed(self.update_rssi_width)

        # 時間軸ズームスライダー（表示期間の割合）
        ax_time_zoom = plt.axes([0.1, 0.1, 0.3, 0.03])
        self.time_zoom_slider = Slider(ax_time_zoom, 'Time Zoom', 0.01, 1.0,
                                      valinit=1.0, valfmt='%.2f')
        self.time_zoom_slider.on_changed(self.update_time_window_and_plot)

        # 時間軸位置スライダー（表示位置）
        ax_time_pos = plt.axes([0.1, 0.05, 0.3, 0.03])
        self.time_position_slider = Slider(ax_time_pos, 'Time Position', 0.0, 1.0,
                                          valinit=0.0, valfmt='%.2f')
        self.time_position_slider.on_changed(self.update_time_window_and_plot)

        # 透明度スライダー
        ax_alpha = plt.axes([0.45, 0.1, 0.2, 0.03])
        self.alpha_slider = Slider(ax_alpha, 'Alpha', 0.1, 1.0,
                                  valinit=0.7, valfmt='%.1f')
        self.alpha_slider.on_changed(self.update_alpha)

        # マーカーサイズスライダー
        ax_marker = plt.axes([0.45, 0.05, 0.2, 0.03])
        self.marker_slider = Slider(ax_marker, 'Marker Size', 0.5, 10.0,
                                   valinit=3.0, valfmt='%.1f')
        self.marker_slider.on_changed(self.update_marker_size)

        # プロットスタイル選択
        ax_style = plt.axes([0.78, 0.1, 0.15, 0.15])
        self.style_radio = RadioButtons(ax_style, ('o-', 'o', '-', '.', 's-'))
        self.style_radio.on_clicked(self.update_style)

        # メディエーター表示/非表示チェックボックス
        if len(self.mediators) > 0:
            ax_check = plt.axes([0.78, 0.3, 0.15, 0.4])
            mediator_labels = [med.split('-')[-1] for med in self.mediators]  # 短縮表示
            self.mediator_check = CheckButtons(ax_check, mediator_labels)
            for i, mediator in enumerate(self.mediators):
                setattr(self, f'show_{mediator}', True)
            self.mediator_check.on_clicked(self.update_mediator_visibility)

        # 保存ボタン
        ax_save = plt.axes([0.7, 0.05, 0.1, 0.04])
        self.save_button = Button(ax_save, 'Save PNG')
        self.save_button.on_clicked(self.save_plot)

        # リセットボタン
        ax_reset = plt.axes([0.82, 0.05, 0.1, 0.04])
        self.reset_button = Button(ax_reset, 'Reset View')
        self.reset_button.on_clicked(self.reset_view)

    def update_plot(self, val):
        """スライダー変更時の更新"""
        self.plot_data()

    def update_time_window_and_plot(self, val):
        """時間ウィンドウ変更時の更新"""
        self.update_time_window()
        self.plot_data()

    def update_rssi_width(self, val):
        """RSSI範囲幅変更時の更新"""
        self.rssi_range_width = val
        self.plot_data()

    def reset_view(self, event):
        """ビューをリセット"""
        # 時間軸を全範囲に戻す
        self.time_zoom_slider.reset()
        self.time_position_slider.reset()

        # その他のスライダーもリセット
        self.rssi_range_slider.reset()
        self.rssi_width_slider.reset()
        self.alpha_slider.reset()
        self.marker_slider.reset()

        # ビュー更新
        self.update_time_window()
        self.plot_data()

    def update_time_range(self, val):
        """時間範囲変更時の更新（後方互換性のため残す）"""
        self.plot_data()

    def update_alpha(self, val):
        """透明度変更時の更新"""
        self.alpha_val = val
        self.plot_data()

    def update_marker_size(self, val):
        """マーカーサイズ変更時の更新"""
        self.marker_size = val
        self.plot_data()

    def update_line_width(self, val):
        """線の太さ変更時の更新"""
        self.line_width = val
        self.plot_data()

    def update_style(self, label):
        """プロットスタイル変更時の更新"""
        self.marker_style = label
        self.plot_data()

    def update_mediator_visibility(self, label):
        """メディエーター表示/非表示切り替え"""
        # 短縮表示から元のメディエーター名を復元
        for mediator in self.mediators:
            if mediator.split('-')[-1] == label:
                current_state = getattr(self, f'show_{mediator}', True)
                setattr(self, f'show_{mediator}', not current_state)
                break
        self.plot_data()

    def save_plot(self, event):
        """現在のプロットを保存"""
        filename = f"interactive_rssi_{self.uuid.split('-')[0]}.png"
        self.fig.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"グラフを保存しました: {filename}")

    def get_data_summary(self, df):
        """
        データの統計情報を表示

        Args:
            df (pandas.DataFrame): RSSIデータ
        """
        if df.empty:
            print("データがありません。")
            return

        print("\n=== データ統計 ===")
        print(f"データ数: {len(df)}")
        print(f"期間: {df['Timestamp'].min()} ～ {df['Timestamp'].max()}")
        print(f"期間長: {df['Timestamp'].max() - df['Timestamp'].min()}")
        print(f"RSSI 統計:")
        print(f"  最小値: {df['RSSI'].min()} dBm")
        print(f"  最大値: {df['RSSI'].max()} dBm")
        print(f"  平均値: {df['RSSI'].mean():.2f} dBm")
        print(f"  標準偏差: {df['RSSI'].std():.2f} dBm")

        if 'MediatorUID' in df.columns:
            mediator_count = df['MediatorUID'].nunique()
            print(f"メディエーター数: {mediator_count}")
            if mediator_count <= 10:
                print("メディエーター別データ数:")
                mediator_counts = df['MediatorUID'].value_counts()
                for mediator, count in mediator_counts.items():
                    print(f"  {mediator}: {count} 件")

def main():
    parser = argparse.ArgumentParser(description='RSSI データ分析ツール')
    parser.add_argument('--db', default='beacone.db', help='SQLiteデータベースファイルのパス')
    parser.add_argument('--uuid', help='分析対象のBeacon UUID')
    parser.add_argument('--list-uuids', action='store_true', help='利用可能なUUIDを表示')
    parser.add_argument('--list-mediators', action='store_true', help='利用可能なMediatorを表示')
    parser.add_argument('--mediator', help='分析対象のMediator UID（カンマ区切りで複数指定可能）')
    parser.add_argument('--start-date', help='開始日時 (YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('--end-date', help='終了日時 (YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('--csv-output', help='CSV出力ファイルパス')
    parser.add_argument('--graph-output', help='グラフ出力ファイルパス (PNG)')
    parser.add_argument('--no-mediator-split', action='store_true',
                       help='メディエーターごとの色分けを無効にする')
    parser.add_argument('--interactive', action='store_true',
                       help='インタラクティブな調節可能なUIで表示')

    args = parser.parse_args()

    try:
        analyzer = RSSIAnalyzer(args.db)

        if args.list_uuids:
            print("利用可能なBeacon UUID (Beaconテーブルより):")
            print("-" * 80)
            beacon_data = analyzer.get_available_uuids()
            for i, (uuid, description) in enumerate(beacon_data, 1):
                print(f"{i:2d}. {uuid}")
                print(f"    Description: {description if description else 'No Description'}")
                print()
            return

        if args.list_mediators:
            print("利用可能なMediator UID:")
            mediators = analyzer.get_available_mediators()
            for i, mediator in enumerate(mediators, 1):
                print(f"{i:2d}. {mediator}")
            return

        if not args.uuid:
            print("エラー: UUIDを指定してください (--uuid オプション)")
            print("利用可能なUUIDを確認するには --list-uuids オプションを使用してください")
            return

        # メディエーター指定の処理
        mediator_uids = None
        if args.mediator:
            if ',' in args.mediator:
                # カンマ区切りで複数指定
                mediator_uids = [m.strip() for m in args.mediator.split(',')]
            else:
                # 単一指定
                mediator_uids = args.mediator.strip()

            # 指定されたUUIDで利用可能なメディエーターを確認
            available_mediators = analyzer.get_mediators_for_uuid(args.uuid)
            if isinstance(mediator_uids, list):
                invalid_mediators = [m for m in mediator_uids if m not in available_mediators]
                if invalid_mediators:
                    print(f"警告: 指定されたUUID {args.uuid} では以下のメディエーターは利用できません: {invalid_mediators}")
                    print(f"利用可能なメディエーター: {available_mediators}")
            else:
                if mediator_uids not in available_mediators:
                    print(f"警告: 指定されたUUID {args.uuid} ではメディエーター {mediator_uids} は利用できません")
                    print(f"利用可能なメディエーター: {available_mediators}")

        # データ抽出
        df = analyzer.extract_rssi_data(args.uuid, args.start_date, args.end_date, mediator_uids)

        if df.empty:
            return

        # 統計情報表示
        analyzer.get_data_summary(df)

        # CSV出力
        if args.csv_output:
            analyzer.save_to_csv(df, args.csv_output)

        # グラフ作成
        if args.interactive:
            # インタラクティブなUIで表示
            print("\nインタラクティブなグラフを起動中...")
            print("操作方法:")
            print("- RSSI Min: RSSI範囲の下限を調整")
            print("- RSSI Width: 表示するRSSI範囲の幅を調整")
            print("- Time Zoom: 時間軸のズームレベル (0.01=1%, 1.0=100%)")
            print("- Time Position: 表示する時間範囲の位置 (0.0=開始, 1.0=終了)")
            print("- Alpha: 線の透明度を調整")
            print("- Marker Size: マーカーサイズを調整")
            print("- ラジオボタンでプロットスタイルを変更")
            print("- チェックボックスでメディエーターの表示/非表示を切り替え")
            print("- 'Save PNG'ボタンで現在の状態を画像保存")
            print("- 'Reset View'ボタンですべての設定をリセット")
            analyzer.plot_interactive_rssi_timeline(df, args.uuid)
        else:
            # 従来の静的グラフ
            show_mediators = not args.no_mediator_split
            analyzer.plot_rssi_timeline(df, args.uuid, args.graph_output, show_mediators)

    except Exception as e:
        print(f"エラーが発生しました: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
