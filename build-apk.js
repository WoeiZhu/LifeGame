// 一鍵產出可安裝的簽名 APK：www → cap sync → gradle assembleRelease → dist/
// 用法：npm run apk
const { execSync } = require("child_process");
const fs = require("fs");
const path = require("path");

// 本機工具鏈位置（若之後升級或搬移，改這兩行即可）
const JAVA_HOME = process.env.JAVA_HOME || "C:\\Program Files\\Eclipse Adoptium\\jdk-21.0.12.8-hotspot";
const ANDROID_HOME = process.env.ANDROID_HOME || "D:\\Android\\Sdk";

for (const [name, p] of [["JAVA_HOME", JAVA_HOME], ["ANDROID_HOME", ANDROID_HOME]]) {
  if (!fs.existsSync(p)) throw new Error(`${name} 不存在：${p}`);
}

const env = { ...process.env, JAVA_HOME, ANDROID_HOME, ANDROID_SDK_ROOT: ANDROID_HOME };
const run = (cmd) => execSync(cmd, { stdio: "inherit", env });

console.log("\n[1/3] 產生 www/");
run("node build-www.js");

console.log("\n[2/3] 同步到 Android 專案");
run("npx cap sync android");

console.log("\n[3/3] 建置 release APK");
// Node 在 Windows 需要透過 shell 才能執行 .bat
execSync(`"${path.resolve("android", "gradlew.bat")}" assembleRelease --no-daemon`, {
  cwd: path.resolve("android"),
  stdio: "inherit",
  env,
});

const src = path.join("android", "app", "build", "outputs", "apk", "release", "app-release.apk");
const version = JSON.parse(fs.readFileSync("package.json", "utf8")).version;
const dst = path.join("dist", `LifeGame-${version}.apk`);
fs.mkdirSync("dist", { recursive: true });
fs.copyFileSync(src, dst);

const mb = (fs.statSync(dst).size / 1024 / 1024).toFixed(2);
console.log(`\n✅ 完成：${dst}（${mb} MB）— 這個檔案可以直接傳給朋友安裝`);