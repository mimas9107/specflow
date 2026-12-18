/** 將 ISO 時間格式化為本地 HH:mm；無效值回傳 --:--。 */
export function formatHHmm(iso: string | null | undefined): string {
  if (!iso) {
    return "--:--";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "--:--";
  }
  const hh = String(date.getHours()).padStart(2, "0");
  const mm = String(date.getMinutes()).padStart(2, "0");
  return `${hh}:${mm}`;
}
