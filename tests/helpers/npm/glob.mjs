// glob replaced by the one of Node.js, for the call in indexer.ts
import { globSync } from "node:fs";

export const glob = async (pattern, { cwd, ignore }) => globSync(pattern, { cwd, exclude: ignore }).sort();
