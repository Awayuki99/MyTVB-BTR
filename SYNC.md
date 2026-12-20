# Speed Boost 更新與建置

這份原始碼把 Speed Boost 的點播加速與彈幕設定移植到 [MyTVB v2.1.40](https://github.com/qianxuntudou-ops/MyTVB/commit/c8bf3539d3393a64bb7dbc33ab8d65de7c9a0df7)（versionCode 134）。分支來源為 [Speed Boost v2.1.23](https://github.com/nitansde/MyTVB-Speed-Boost/tree/v2.1.23)，ZIP 內 1,149 個檔案均與該標籤相符。

## 在電視上試用

測試版使用獨立套件名稱 `com.mytvb.speedboost.preview`，可以和原版或舊版並存。它有自己的登入狀態與設定。若系統顯示兩個 MyTVB，可從應用程式資訊核對版本。進入「設定 → CDN 加速」，開啟 Debug 後播放一般影片即可檢查節點。直播加速仍未接入。

若要覆蓋既有的 Speed Boost，須使用相同套件名稱和原發行者簽章。請保留舊版與資料。應用程式的更新檢查指向 nitansde/MyTVB-Speed-Boost，僅能取得該作者實際發布的版本。測試版請手動更新。

## 從原始碼建置

使用 JDK 17 或 21、Android SDK 35、Build Tools 35.0.0、NDK 25.1.8937393 和 CMake 3.22.1。Windows 可用 Android Studio 開啟專案並指定 SDK，或設定 ANDROID_HOME 後在專案根目錄執行以下命令。

```powershell
.\gradlew.bat :app:testDebugUnitTest --tests "com.mytvb.feature.player.*" --tests "com.mytvb.feature.settings.*" "-PapplicationId=com.mytvb.speedboost.preview"
.\gradlew.bat :app:assembleDebug "-PapplicationId=com.mytvb.speedboost.preview"
```

測試 APK 位於 `app/build/outputs/apk/debug/app-debug.apk`。第一次建置會從網路下載相依套件。

## 日後跟進原版

隨附的 patch 只含相對於原版的分支差異。已解開完整原始碼 ZIP 的使用者不需要再套用。要保留 Git 歷史，可把 patch 放在工作目錄，再用 Git Bash 執行以下命令，在全新資料夾重建這次整合。

```bash
git clone https://github.com/qianxuntudou-ops/MyTVB.git MyTVB-local
cd MyTVB-local
git switch -c speed-boost c8bf3539d3393a64bb7dbc33ab8d65de7c9a0df7
git apply --index ../Speed-Boost-on-MyTVB-2.1.40.patch
git diff --cached --stat
```

檢查後自行將這次整合存為本機提交。下次原版更新時，在乾淨的 speed-boost 分支執行 `git fetch origin` 與 `git merge --no-commit --no-ff origin/main`。若有衝突，先核對下列項目再完成合併。

- 保留 BTR 分段指定的節點。一般請求則沿用原版的 CDN 評分、換線與續傳。播放中關閉 BTR 時，檢查剩餘資料是否從原線路續傳。
- 檢查橫向與直向設定頁、播放器選單、彈幕密度和速度，並重跑上面的單元測試。
- 確認版本號、version.json、發行 APK 名稱和更新來源相符。若自行維護公開發行版，請更改 ApkUpdater.kt 與 scripts/verify_release_assets.sh 中的倉庫，並使用自己的長期簽章。不要把簽章私鑰放入原始碼。
