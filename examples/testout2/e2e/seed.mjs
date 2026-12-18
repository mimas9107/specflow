// 每次 E2E 執行前，將 baseline 匯出檔複製到 runtime EXPORT_DIR。
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const runtimeDir = path.join(root, "e2e", ".export-runtime");
const baselineDir = path.join(root, "e2e", "baseline");

fs.mkdirSync(runtimeDir, { recursive: true });
for (const name of fs.readdirSync(runtimeDir)) {
  fs.rmSync(path.join(runtimeDir, name), { recursive: true, force: true });
}
for (const name of fs.readdirSync(baselineDir)) {
  fs.copyFileSync(path.join(baselineDir, name), path.join(runtimeDir, name));
}
