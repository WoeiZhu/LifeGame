// 產生 www/ —— 給 Capacitor 打包 App 用的乾淨網頁根目錄
// 只複製 App 真正需要的檔案（不含 data/_cache、photo 等原始素材）
// 用法：node build-www.js
const fs = require("fs");
const path = require("path");

const OUT = "www";
const ITEMS = [
  "index.html",
  "support.js",
  "manifest.webmanifest",
  "sw.js",
  "icons",
  "vendor",
  "assets/partners",
  ["data/game_data.js", "data/game_data.js"],
];

fs.rmSync(OUT, { recursive: true, force: true });

function copy(src, dst) {
  const st = fs.statSync(src);
  if (st.isDirectory()) {
    fs.mkdirSync(dst, { recursive: true });
    for (const f of fs.readdirSync(src)) copy(path.join(src, f), path.join(dst, f));
  } else {
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    fs.copyFileSync(src, dst);
  }
}

let n = 0;
for (const item of ITEMS) {
  const [src, rel] = Array.isArray(item) ? item : [item, item];
  if (!fs.existsSync(src)) throw new Error("缺少檔案：" + src);
  copy(src, path.join(OUT, rel));
  n++;
}

// 體積統計
let bytes = 0;
(function walk(d) {
  for (const f of fs.readdirSync(d)) {
    const p = path.join(d, f);
    const st = fs.statSync(p);
    st.isDirectory() ? walk(p) : (bytes += st.size);
  }
})(OUT);

console.log(`已產生 ${OUT}/：${n} 個項目，合計 ${(bytes / 1024 / 1024).toFixed(2)} MB`);