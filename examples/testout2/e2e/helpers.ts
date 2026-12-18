import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const exportDir = path.join(projectRoot, "e2e", ".export-runtime");
export const baselineDir = path.join(projectRoot, "e2e", "baseline");

/** 還原 baseline 匯出檔（每個測試開始前呼叫，確保互不影響）。 */
export function resetExportDir(): void {
  fs.mkdirSync(exportDir, { recursive: true });
  for (const name of fs.readdirSync(exportDir)) {
    fs.rmSync(path.join(exportDir, name), { recursive: true, force: true });
  }
  for (const name of fs.readdirSync(baselineDir)) {
    fs.copyFileSync(path.join(baselineDir, name), path.join(exportDir, name));
  }
}

export function exportFilePath(name: string): string {
  return path.join(exportDir, name);
}

export function clearExportDir(): void {
  for (const name of fs.readdirSync(exportDir)) {
    fs.rmSync(path.join(exportDir, name), { recursive: true, force: true });
  }
}
