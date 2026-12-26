import { readFile, realpath, stat } from 'node:fs/promises';
import { join, sep } from 'node:path';
import { keywordSearch, type KeywordSearchResult } from './search.js';
import { getDb } from './db.js';

const DOCS_BASE_PATH = process.env.DOCS_PATH || '/opt/docs';
const DOC_SETS = ['hass-developer', 'hass-user'];

export async function searchDocs(args: {
  query: string;
  doc_set?: string;
  limit?: number;
}): Promise<KeywordSearchResult> {
  return keywordSearch(args.query, args.limit || 10, args.doc_set);
}

/**
 * Real path of a file in a doc set, null if there is none. Throws if the path
 * leads out of the doc set, by "../" or by a symbolic link.
 */
async function resolveDoc(docSet: string, filePath: string): Promise<string | null> {
  const outside = () => new Error(`Invalid file_path: ${filePath} is outside the documentation folder ${docSet}`);

  // Checked before touching the file, so the answer does not tell whether a file outside exists
  const folder = join(DOCS_BASE_PATH, docSet);
  const path = join(folder, filePath);
  if (path !== folder && !path.startsWith(folder + sep)) throw outside();

  const realFolder = await realpath(folder).catch(() => null);
  const realFile = await realpath(path).catch(() => null);
  if (!realFolder || !realFile) return null;
  if (realFile !== realFolder && !realFile.startsWith(realFolder + sep)) throw outside();
  return (await stat(realFile)).isFile() ? realFile : null;
}

export async function readDoc(args: {
  file_path: string;
  doc_set?: string;
}): Promise<string> {
  // Determine which doc set to look in
  const docSets = args.doc_set ? [args.doc_set] : DOC_SETS;
  for (const docSet of docSets) {
    if (!DOC_SETS.includes(docSet)) {
      throw new Error(`Invalid doc_set: ${docSet} (expected one of: ${DOC_SETS.join(', ')})`);
    }
  }

  for (const docSet of docSets) {
    const file = await resolveDoc(docSet, args.file_path);
    if (file) return readFile(file, 'utf-8');
  }

  throw new Error(`Document not found: ${args.file_path} (searched in: ${docSets.join(', ')})`);
}

export function getDocStats(): {
  total_files: number;
  total_chunks: number;
  total_links: number;
  doc_sets: Array<{ name: string; files: number; chunks: number }>;
} {
  const db = getDb();

  const total_files = (db.prepare('SELECT COUNT(*) as count FROM files').get() as { count: number }).count;
  const total_chunks = (db.prepare('SELECT COUNT(*) as count FROM chunks').get() as { count: number }).count;
  const total_links = (db.prepare('SELECT COUNT(*) as count FROM links').get() as { count: number }).count;

  const doc_sets = db.prepare(`
    SELECT f.doc_set as name,
           COUNT(DISTINCT f.id) as files,
           COUNT(c.id) as chunks
    FROM files f
    LEFT JOIN chunks c ON c.file_id = f.id
    GROUP BY f.doc_set
  `).all() as Array<{ name: string; files: number; chunks: number }>;

  return { total_files, total_chunks, total_links, doc_sets };
}
