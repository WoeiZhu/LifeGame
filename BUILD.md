# 打包說明

三種產物都是同一份 `index.html`，離線可玩、進度自動存檔。

| 產物 | 指令 | 用途 |
|---|---|---|
| `dist/LifeGame-*.apk` | `npm run apk` | Android App，傳給朋友側載安裝 |
| `LifeGame-single.html` | `npm run build:single` | 單一 HTML 檔（含資料、圖片、React、字型），雙擊即玩 |
| 網站 | 直接推 GitHub Pages | 也是 PWA，手機可「加到主畫面」離線玩 |

## Android APK

```bash
npm run apk
```

會依序做：`build-www.js` 產生乾淨的 `www/` → `cap sync android` → Gradle `assembleRelease`
→ 複製到 `dist/LifeGame-<版本>.apk`。約 1 分鐘，成品 6 MB。

版本號改 `package.json` 的 `version`；若要讓 Android 認得是「新版」而非重裝，
同時把 `android/app/build.gradle` 的 `versionCode` +1。

### 建置環境

已安裝在本機，換電腦才需要重來：

- JDK 21 — `C:\Program Files\Eclipse Adoptium\jdk-21.0.12.8-hotspot`
- Android SDK 36 — `D:\Android\Sdk`（platform-tools、platforms;android-36、build-tools;36.0.0）

路徑寫在 `build-apk.js` 開頭，搬移時改那兩行即可。

### 簽名金鑰 ⚠️

`keystore/lifegame.jks`（密碼 `lifegame2026`，alias `lifegame`）。設定在 `android/keystore.properties`。
兩者都已列入 `.gitignore`。

**這個檔案要自己備份好。** 弄丟就無法對已安裝的 App 發布更新 —— 朋友必須先移除舊版才能裝新版。

## 朋友怎麼安裝

1. 把 `dist/LifeGame-*.apk` 傳給對方（LINE、雲端硬碟都行）
2. 手機上點開檔案 → 系統會問「允許從此來源安裝應用程式」→ 允許
3. 裝好後完全離線可玩，不需要網路

Play 商店的「Play 保護機制」可能對未上架的 App 跳一次警告，選「仍要安裝」即可。

## 離線化做了什麼

`support.js`（dc-runtime）原本會在執行時去 unpkg 抓 React/ReactDOM。
現在 `index.html` 在載入 `support.js` 前先設好 `window.__resources`，把那兩個 CDN 網址
導向 `vendor/` 下的本地檔（這是 runtime 內建的機制，見 `support.js` 的 `cdnScriptFor`）。
Google Fonts 也改成 `vendor/manrope-latin.woff2` 的本地 `@font-face`。

遊戲主體是純 JS（不是 JSX），`support.js` 用 `new Function` 直接執行，
所以 Babel standalone 從來不會被載入 —— 這部分不需要預先編譯。

## 存檔

`index.html` 的 `saveGame()` / `loadGame()`，key 為 `lifegame.save`，
在每次 `render()` 後寫入 localStorage。結算完成的局不會被還原（避免結算畫面重播），
下次開啟直接開新局。要中途重來：說明彈窗（右上 `?`）裡的「🔄 重新開始」。
存檔格式若之後有不相容改動，把 `SAVE_V` +1 即可讓舊檔自動作廢。