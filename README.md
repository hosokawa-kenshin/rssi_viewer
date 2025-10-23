# RSSI Viewer

SQLiteデータベース `beacone.db` から特定のUUIDのRSSIデータを抽出してCSV化し、時系列グラフを作成するツールです。

## 機能

- SQLiteデータベースからRSSIデータの抽出
- CSVファイルへのデータエクスポート
- 時系列グラフの生成（PNG形式）
- メディエーターごとの色分け表示
- メディエーター指定による絞り込み
- データ統計情報の表示
- 日時範囲指定による抽出

## 使用方法

### 1. 利用可能なUUIDを確認（Descriptionとともに表示）

```bash
python rssi_analyzer.py --list-uuids
```

出力例:
```
利用可能なBeacon UUID (Beaconテーブルより):
--------------------------------------------------------------------------------
 1. 29c33650-e76a-45bd-bd40-1b5522e505de
    Description: hirata

 2. a1e6bcf5-d65b-4958-93fd-6d2ff4563f20
    Description: hosokawa

 3. f18568da-0182-4d20-bac3-076c9a0cf58d
    Description: miyake
```

### 2. 利用可能なメディエーターを確認

```bash
python rssi_analyzer.py --list-mediators
```

### 3. 特定のUUIDのデータを抽出・グラフ化

```bash
python rssi_analyzer.py --uuid "29c33650-e76a-45bd-bd40-1b5522e505de" --csv-output "hirata_rssi.csv" --graph-output "hirata_timeline.png"
```

### 4. 特定のメディエーターのみのデータを抽出

```bash
python rssi_analyzer.py --uuid "a1e6bcf5-d65b-4958-93fd-6d2ff4563f20" \
  --mediator "blescanner-273fd8" \
  --csv-output "hosokawa_single_mediator.csv" --graph-output "hosokawa_single_mediator.png"
```

### 5. 複数のメディエーターを指定してデータを抽出

```bash
python rssi_analyzer.py --uuid "00000000-017c-1001-b000-001c4db7979b" \
  --mediator "blescanner-273fd8,blescanner-267ec8" \
  --csv-output "multiple_mediators.csv" --graph-output "multiple_mediators.png"
```

### 6. 日時範囲を指定してデータを抽出

```bash
python rssi_analyzer.py --uuid "00000000-017c-1001-b000-001c4db7979b"
  --start-date "2025-10-01 00:00:00"
  --end-date "2025-10-10 23:59:59"
  --csv-output "rssi_filtered.csv" --graph-output "rssi_filtered.png"
```

### 7. インタラクティブUIで動的にグラフを調整

```bash
python rssi_analyzer.py --uuid "29c33650-e76a-45bd-bd40-1b5522e505de" --interactive
```

**インタラクティブUIの機能:**
- **Time Zoom**: 時間軸のズームレベル (0.01=1%, 1.0=100%) - ブラウザのような時系列の伸び縮み
- **Time Position**: 表示する時間範囲の位置 (0.0=開始, 1.0=終了) - 時間軸のスクロール
- **RSSI Min**: RSSI範囲の下限を調整
- **RSSI Width**: 表示するRSSI範囲の幅を調整
- **Alpha**: 線の透明度を調整
- **Marker Size**: マーカーサイズを調整
- **プロットスタイル**: 線グラフ、点のみ、線のみなどを選択
- **メディエーター表示切り替え**: 個別メディエーターの表示/非表示
- **Save PNG**: 現在の表示状態を画像保存
- **Reset View**: すべての設定をリセット

### 8. 散布図で表示（年単位のデータでの点の重複を回避）

```bash
python rssi_analyzer.py --uuid "29c33650-e76a-45bd-bd40-1b5522e505de"
  --plot-type "scatter"
  --graph-output "rssi_scatter.png"
```

### 9. メディエーターごとの色分けを無効にしてグラフ作成

```bash
python rssi_analyzer.py --uuid "00000000-017c-1001-b000-001c4db7979b" \
  --no-mediator-split \
  --graph-output "rssi_single_color.png"
```

## オプション

| オプション | 説明 | 例 |
|-----------|------|-----|
| `--db` | SQLiteデータベースファイルのパス | `--db beacone.db` |
| `--uuid` | 分析対象のBeacon UUID | `--uuid "00000000-017c-1001-b000-001c4db7979b"` |
| `--list-uuids` | 利用可能なUUIDを表示 | `--list-uuids` |
| `--list-mediators` | 利用可能なMediatorを表示 | `--list-mediators` |
| `--mediator` | 分析対象のMediator UID（カンマ区切りで複数指定可能） | `--mediator "blescanner-273fd8"` |
| `--start-date` | 開始日時 (YYYY-MM-DD HH:MM:SS) | `--start-date "2025-10-01 00:00:00"` |
| `--end-date` | 終了日時 (YYYY-MM-DD HH:MM:SS) | `--end-date "2025-10-10 23:59:59"` |
| `--csv-output` | CSV出力ファイルパス | `--csv-output "data.csv"` |
| `--graph-output` | グラフ出力ファイルパス (PNG) | `--graph-output "graph.png"` |
| `--no-mediator-split` | メディエーターごとの色分けを無効化 | `--no-mediator-split` |
| `--interactive` | インタラクティブな調節可能なUIで表示 | `--interactive` |

## 必要なパッケージ

- pandas
- matplotlib
- seaborn
- sqlite3 (Python標準ライブラリ)

## データベース構造

このツールは以下の構造のSQLiteデータベースを想定しています：

### Signalテーブル
```sql
CREATE TABLE Signal (
  ID int PRIMARY KEY,
  BeaconUUID char(36),
  MediatorUID char(36),
  RSSI int,
  Timestamp datetime,
  Description varchar(255),
  FOREIGN KEY (BeaconUUID) REFERENCES Beacon(UUID),
  FOREIGN KEY (MediatorUID) REFERENCES Mediator(UID)
);
```

## 出力例

### 統計情報
```
抽出されたデータ数: 27 件
期間: 2025-10-02 16:22:24+09:00 ～ 2025-10-15 12:50:35+09:00
RSSI範囲: -99 ～ -88 dBm

=== データ統計 ===
データ数: 27
期間: 2025-10-02 16:22:24+09:00 ～ 2025-10-15 12:50:35+09:00
期間長: 12 days 20:28:11
RSSI 統計:
  最小値: -99 dBm
  最大値: -88 dBm
  平均値: -93.59 dBm
  標準偏差: 2.79 dBm
メディエーター数: 5
```

### CSVファイル形式
```csv
BeaconUUID,MediatorUID,RSSI,Timestamp
00000000-017c-1001-b000-001c4db7979b,blescanner-267ec8,-97,2025-10-02 16:22:24+09:00
00000000-017c-1001-b000-001c4db7979b,blescanner-2713ec,-99,2025-10-02 16:23:03+09:00
...
```

## グラフの特徴

### 静的グラフ（PNG出力）
- 横軸：時間
- 縦軸：RSSI (dBm)
- メディエーターごとに異なる色で表示（オプション）
- 3つのプロットタイプ：線グラフ、散布図、両方
- データ量に応じた自動調整（マーカーサイズ、線の太さ、透明度）
- 期間に応じた時間軸フォーマット自動調整
- グリッド表示で読みやすさを向上
- 高解像度（300 DPI）で保存

### インタラクティブUI
- **リアルタイム調整**: スライダーによる即座の表示更新
- **時間軸制御**:
  - **ズーム機能**: 1%から100%まで任意の期間を拡大表示
  - **パン機能**: 時間軸上を自由にスクロール
  - **ブラウザライクな操作**: 直感的な時系列ナビゲーション
- **RSSI範囲制御**:
  - 下限値の調整
  - 表示幅の動的変更
- **表示設定**:
  - 透明度調整
  - マーカーサイズ変更
  - プロットスタイル選択
- **メディエーター制御**: 個別の表示/非表示切り替え
- **ビュー管理**:
  - 現在の状態をPNG保存
  - ワンクリックでの設定リセット
