/**
 * Which flagged-areas data file the /flagged-areas page shows for a
 * ?place= value. Langtang is the default (no parameter): the page's
 * existing copy, detachment pre-fills, stable-ground controls and
 * calibrated-rule wording are Langtang-only and must never be shown
 * for another place. Every other place gets its own run label, run
 * link and honesty note, and the page gates its Langtang-only blocks
 * behind isLangtang.
 *
 * Each file follows the Langtang file's shape
 * (schema_version "sarguardian-flagged-areas/1.0") and was derived the
 * same way — Stage 2 result file + Stage 1 screen geojson — so the
 * page's estimator, panels and map work unchanged. The Weisshorn
 * exception is documented in its file: the two D138-flagged polygons'
 * velocities are measured on the D037 series pairs, following the run
 * analysis, and their home series in the file is D037.
 */
import langtangRaw from '../data/langtangRun46733755242FlaggedAreas.json';
import budhiFd24Raw from './data/budhiGandakiFd24Run47155273232FlaggedAreas.json';
import budhiFd27Raw from './data/budhiGandakiFd27Run47548484504FlaggedAreas.json';
import budhiFd28Raw from './data/budhiGandakiFd28Run47563465963FlaggedAreas.json';
import iliamnaRaw from './data/iliamnaRun48536578326FlaggedAreas.json';
import weisshornRaw from './data/weisshornRun48542204194FlaggedAreas.json';
import humantayRaw from './data/humantayRun48550347697FlaggedAreas.json';
import devastatorCreekRaw from './data/devastatorCreekRun48561489156FlaggedAreas.json';
import shintaphuTshoRaw from './data/shintaphuTshoRun48585884940FlaggedAreas.json';
import type { FlaggedAreasFile } from './flaggedAreaMath';

export type FlaggedAreasPlace = {
  slug: string;
  label: string;
  eyebrow: string;
  /** Shown in the header, e.g. "Run #23" (Langtang) or "FD-24". */
  runLabel: string;
  runUrl: string;
  data: FlaggedAreasFile;
  /** True only for Langtang — the page's Langtang-only copy hangs off this. */
  isLangtang: boolean;
};

function place(
  slug: string,
  label: string,
  eyebrow: string,
  runLabel: string,
  githubRunId: number,
  raw: unknown,
): FlaggedAreasPlace {
  return {
    slug,
    label,
    eyebrow,
    runLabel,
    runUrl: `https://github.com/moshiour0/SARGuardian-Monorepo/actions/runs/${githubRunId}`,
    data: raw as unknown as FlaggedAreasFile,
    isLangtang: slug === 'langtang',
  };
}

export const FLAGGED_AREAS_PLACES: FlaggedAreasPlace[] = [
  place(
    'langtang',
    'Langtang, Gosaikunda-04',
    'SARGUARDIAN · LANGTANG, GOSAIKUNDA-04',
    'Run #23',
    47095445346,
    langtangRaw,
  ),
  place(
    'budhi-fd24',
    'Budhi Gandaki (original AOI)',
    'SARGUARDIAN · BUDHI GANDAKI — FD-24',
    'FD-24',
    47155273232,
    budhiFd24Raw,
  ),
  place(
    'budhi-fd27',
    'Budhi Gandaki (FD-24 re-run)',
    'SARGUARDIAN · BUDHI GANDAKI — FD-27',
    'FD-27',
    47548484504,
    budhiFd27Raw,
  ),
  place(
    'budhi-fd28',
    'Budhi Gandaki (corrected AOI)',
    'SARGUARDIAN · BUDHI GANDAKI — FD-28',
    'FD-28',
    47563465963,
    budhiFd28Raw,
  ),
  place(
    'iliamna',
    'Iliamna, Alaska',
    'SARGUARDIAN · ILIAMNA, ALASKA',
    'Run #48',
    48536578326,
    iliamnaRaw,
  ),
  place(
    'weisshorn',
    'Weisshorn, Switzerland',
    'SARGUARDIAN · WEISSHORN, SWITZERLAND',
    'Run #49',
    48542204194,
    weisshornRaw,
  ),
  place(
    'humantay',
    'Laguna Humantay, Peru',
    'SARGUARDIAN · LAGUNA HUMANTAY, PERU',
    'Run #50',
    48550347697,
    humantayRaw,
  ),
  place(
    'devastator-creek',
    'Devastator Creek, British Columbia',
    'SARGUARDIAN · DEVASTATOR CREEK, BC',
    'Run #51',
    48561489156,
    devastatorCreekRaw,
  ),
  place(
    'shintaphu-tsho',
    'Shintaphu Tsho, Bhutan',
    'SARGUARDIAN · SHINTAPHU TSHO, BHUTAN',
    'Run #53',
    48585884940,
    shintaphuTshoRaw,
  ),
];

/**
 * Resolve ?place= from a query string (window.location.search). Unknown
 * or missing values fall back to Langtang, so every existing link and
 * bookmark keeps showing exactly what it showed before.
 */
export function resolveFlaggedAreasPlace(search: string): FlaggedAreasPlace {
  const slug = new URLSearchParams(search).get('place')?.trim().toLowerCase() ?? '';
  return FLAGGED_AREAS_PLACES.find((candidate) => candidate.slug === slug) ?? FLAGGED_AREAS_PLACES[0];
}
