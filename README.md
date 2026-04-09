# PC-_-
PCで家計簿を使用するアプリ

## ■アプリ概要
「家計簿くん」は、カレンダー形式で収支を管理できるデスクトップアプリです。  
日付単位での収入・支出の把握と、グラフによる可視化を目的としています。  

ユーザーが直感的に入力できること、あとから収支の推移を把握しやすいことを重視して設計しています。  

## ■　開発背景
スマホではなくPCで日々の支出を「いつ・何に使ったか」を直感的に把握できるツールが欲しいと考え、  
カレンダーUIをベースにした家計簿アプリを開発しました。  

## ■ 構成
```bash
kakeibo-kun/
│
├─ src/
│   └─ main.py
│
├─ assets/
│   ├─ kakeibo.ico
│   └─ kakeibo.png
│
├─ build/
│   └─ build_kakeibo.bat
│
├─ README.md
```
## ■ 主な機能
 カレンダーによる日別収支管理  
 日付セルのダブルクリックで入力ダイアログを表示  
 収入（青）・支出（赤）の色分け表示  
カテゴリ別の管理・追加機能  
月ごとのカテゴリ内訳（円グラフ）  
年・週単位の推移グラフ  
データの編集・削除  

## ■ 技術スタック
分類	技術  
言語	Python  
GUI	PySide6  
グラフ	matplotlib  
DB	SQLite  
配布	PyInstaller  

## ■ 起動方法（開発環境）
pip install -r requirements.txt
python src/main.py

## ■ 操作画面について
アプリ起動直後＞カレンダーの日付でダブルクリック
<img width="1384" height="920" alt="image" src="https://github.com/user-attachments/assets/975ae3a3-5297-47c3-9342-c82e8cdd186a" />

入力画面
<img width="1389" height="912" alt="image" src="https://github.com/user-attachments/assets/ae3b7dda-79f0-4ac4-abe5-dea406921565" />

収入・支出のデータを登録するとグラフに反映されます  
保存後もそれぞれ編集、削除が可能  
各日付の登録データにマウスを合わせて選択、右クリックで編集できます  
<img width="1360" height="909" alt="image" src="https://github.com/user-attachments/assets/22831c93-0569-4bc7-b2c5-07623f558155" />

ダッシュボード画面
<img width="1392" height="912" alt="image" src="https://github.com/user-attachments/assets/07c0c1c5-73a3-4a70-84b8-9c3381b375e4" />

集計・グラフ画面
各週・月・年ごとのグラフがみれます
<img width="1392" height="913" alt="image" src="https://github.com/user-attachments/assets/2cdeb7c2-ff2c-4116-a0fb-aca3ece47785" />

履歴一覧
入力したデータ履歴のリスト（ここでもデータの編集や削除は可能）
<img width="1386" height="388" alt="image" src="https://github.com/user-attachments/assets/ff69f69c-2209-477c-9399-5567325ff3f3" />

カテゴリ管理画面
ここで任意で追加したい収入・支出の各カテゴリを追加できます
既存カテゴリを削除、配色選択も可能です
<img width="1374" height="911" alt="image" src="https://github.com/user-attachments/assets/f67b1d94-c063-46e8-ae4b-a81c44d5b68e" />



## ■ exe版の使い方
GitHubのReleasesからzipをダウンロード  
解凍  
kakeibo.exe を実行  

