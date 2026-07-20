// 由 index.html 產生自帶資料與圖片的單一檔 LifeGame-single.html
// 用法：node build-single.js
const fs=require("fs"), path=require("path");

let html=fs.readFileSync("index.html","utf8");

// 1) 內嵌 game_data.js
const data=fs.readFileSync("data/game_data.js","utf8").replace(/\s+$/,"");
const dataNeedle='<script src="data/game_data.js"></script>';
if(!html.includes(dataNeedle)) throw new Error("找不到 game_data.js 引用");
html=html.replace(dataNeedle, "<script>\n"+data+"\n</script>");

// 2) 內嵌 assets/partners/*.webp 成 PARTNER_B64（key 例："boy_01"）
const dir="assets/partners";
const b64={};
for(const f of fs.readdirSync(dir).filter(f=>f.endsWith(".webp"))){
  const key=f.replace(/^partner_/,"").replace(/\.webp$/,"");
  b64[key]="data:image/webp;base64,"+fs.readFileSync(path.join(dir,f)).toString("base64");
}
const b64Decl="const PARTNER_B64="+JSON.stringify(b64)+";\n";
// 緊接在 IMG_BASE 宣告後插入
const imgBaseNeedle='const IMG_BASE = "assets/partners/";';
if(!html.includes(imgBaseNeedle)) throw new Error("找不到 IMG_BASE 宣告");
html=html.replace(imgBaseNeedle, imgBaseNeedle+"\n"+b64Decl);

// 3) 改寫 partnerImg 走內嵌圖
const pfnNeedle='function partnerImg(gender,n){ return IMG_BASE+"partner_"+gender+"_"+String(n).padStart(2,\'0\')+".webp"; }';
if(!html.includes(pfnNeedle)) throw new Error("找不到 partnerImg 定義");
html=html.replace(pfnNeedle,
  'function partnerImg(gender,n){ return PARTNER_B64[gender+"_"+String(n).padStart(2,\'0\')]; }');

// 4) 統一為 CRLF（沿用原本單檔匯出風格）
html=html.replace(/\r\n/g,"\n").replace(/\n/g,"\r\n");
fs.writeFileSync("LifeGame-single.html", html);
console.log("已產生 LifeGame-single.html：", Buffer.byteLength(html), "bytes，內嵌圖片", Object.keys(b64).length, "張");
