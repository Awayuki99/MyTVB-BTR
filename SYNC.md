# MyTVB-BTR 更新與建置

這份原始碼把 Speed Boost 的點播加速與彈幕設定移植到 [MyTVB v2.1.40](https://github.com/qianxuntudou-ops/MyTVB/commit/c8bf3539d3393a64bb7dbc33ab8d65de7c9a0df7)（versionCode 134）。分支來源為 [Speed Boost v2.1.23](https://github.com/nitansde/MyTVB-Speed-Boost/tree/v2.1.23)，ZIP 內 1,149 個檔案均與該標籤相符。

## 在電視上試用

本分支使用獨立套件名稱 `com.mytvb.speedboost.preview`。安裝後在啟動器中顯示為 MyTVB-BTR。如果已安裝 2.1.40 預覽版，請從 [Awayuki99/MyTVB-BTR 最新版](https://github.com/Awayuki99/MyTVB-BTR/releases/latest) 下載 APK，直接覆蓋安裝一次。無須解除安裝。原版 MyTVB 與其他套件的設定仍各自獨立。

從 2.1.40.1 起，在「設定 → 關於 → 檢查更新」可查詢本倉庫的最新版，也可在同一頁開啟「啟動檢測更新」。版本資料優先向 GitHub 查詢，網路不通時保留鏡像備援。預發行版不會成為 GitHub 的 Latest。

## 從原始碼建置

使用 JDK 17 或 21、Android SDK 35、Build Tools 35.0.0、NDK 25.1.8937393 和 CMake 3.22.1。Windows 可用 Android Studio 開啟專案並指定 SDK，或設定 ANDROID_HOME 後在專案根目錄執行以下命令。

```powershell
.\gradlew.bat :app:testDebugUnitTest --tests "com.mytvb.feature.player.*" --tests "com.mytvb.core.common.update.*" "-PapplicationId=com.mytvb.speedboost.preview"
.\gradlew.bat :app:assembleDebug "-PapplicationId=com.mytvb.speedboost.preview"
```

測試 APK 位於 `app/build/outputs/apk/debug/app-debug.apk`。第一次建置會從網路下載相依套件。

## 自動跟進原版

[Sync MyTVB and release MyTVB-BTR](https://github.com/Awayuki99/MyTVB-BTR/actions/workflows/sync-btr.yml) 每 6 小時檢查一次 [MyTVB 最新正式版](https://github.com/qianxuntudou-ops/MyTVB/releases/latest)。排程為 UTC 00:23、06:23、12:23、18:23，實際啟動可能稍晚。沒有新版就結束。公開倉庫連續 60 天沒有活動時，[GitHub 會停用排程](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)，可從 Actions 的工作流程頁重新啟用。

- 原版標籤須符合 `v主版.次版.修訂` 且屬於上游 main 的歷史。分支加上第四段，例如原版 `v2.1.41` 對應 `2.1.41.1`。Android 版本代碼會遞增。
- 先在暫存環境做三方合併，保留本倉庫的工作流程、更新來源及文件。檢查 BTR 接入位置，並執行播放器與更新測試。發現未解決的衝突或測試失敗時，請查看對應執行紀錄的摘要與錯誤訊息。
- 建置工作沒有發行私鑰。簽署工作只使用本倉庫 main 的腳本及 `btr-signing` 環境中的 `BTR_ANDROID_KEYSTORE`，並驗證舊版憑證指紋、套件名稱、版本及四種 ABI。僅在確認合併來源可信後才應允許變更 main 上的工作流程與簽署腳本。
- 驗證通過後才推送合併結果，只將 APK 和 `version.json` 放入草稿。原始碼使用 GitHub 按標籤自動提供的 ZIP 和 tar.gz。上傳雜湊相符後才設為 Latest，並再從公開下載連結驗證版本清單和 APK。推送後若上傳中斷，原版與 main 都沒有再變動時，可重新執行接續該次發布。

手動執行請選 main。預設勾選 `check_only`，會完整測試、建置與簽署，但不推送、不發布。取消勾選則等同排程檢查。請勿將試跑的 APK 當成新版本發布。

## 手動處理合併

從本倉庫複製專案後，將原版加入為 upstream。請在乾淨的工作目錄執行下列 Git Bash 命令，並將範例標籤 v2.1.40 換成要合併的原版正式標籤。

```bash
git clone https://github.com/Awayuki99/MyTVB-BTR.git MyTVB-local
cd MyTVB-local
git remote add upstream https://github.com/qianxuntudou-ops/MyTVB.git
git fetch --no-tags upstream refs/tags/v2.1.40
git merge --no-commit --no-ff FETCH_HEAD
```

完成合併前請確認以下項目。

- 保留 BTR 分段指定的節點。一般請求則沿用原版的 CDN 評分、換線與續傳。播放中關閉 BTR 時，檢查剩餘資料是否從原線路續傳。
- 檢查橫向與直向設定頁、播放器選單、彈幕密度和速度，並重跑上面的單元測試。
- 確認版本號、version.json、發行 APK 名稱和更新來源相符。若自行維護公開發行版，請更改 ApkUpdater.kt 與 scripts/verify_release_assets.sh 中的倉庫，並使用自己的長期簽章。不要把簽章私鑰放入原始碼。

## 發布可覆蓋安裝的版本

在本機執行 `./gradlew :app:assembleRelease -PextraAbis=x86,x86_64` 可產生四種架構的 APK。2.1.40.1 沿用 2.1.40 預覽版的 Android Debug 簽章。換電腦或改用 CI 時必須沿用同一把簽章金鑰，否則無法覆蓋安裝。請用 `apksigner verify --print-certs` 比對憑證。

發布時遞增 versionCode 和 versionName，將 APK 依 version.json 的 apk 欄位命名，並把兩個檔案一同上傳至正式 GitHub Release，設為 Latest。標籤可用數字版本，例如 `2.1.40.1`。以 `v` 開頭的標籤會觸發倉庫的發行工作流程。發布後執行 `bash scripts/verify_release_assets.sh`，並比對下載 APK 的 SHA-256。
