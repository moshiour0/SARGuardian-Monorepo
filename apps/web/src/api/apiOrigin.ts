/** Resolve one backend origin for every Vite build target. */
export const SARGUARDIAN_MONOREPO_API_ORIGIN = 'https://sar-guardian-monorepo-api.vercel.app';

export function resolveApiBaseUrl(configured: string | undefined, isDevelopment: boolean): string {
  const override = configured?.trim();
  const fallback = isDevelopment
    ? 'http://localhost:8000'
    : SARGUARDIAN_MONOREPO_API_ORIGIN;
  return (override || fallback).replace(/\/+$/, '');
}
