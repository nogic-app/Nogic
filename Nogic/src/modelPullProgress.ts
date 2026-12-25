export function modelPullProgress(status: string): number {
  const match = /(\d{1,3})%/.exec(status);
  if (!match) return 0;
  return Math.min(100, Math.max(0, Number(match[1])));
}
