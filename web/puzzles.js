/** Static, browser-side curated puzzle API. */
const root = new URL("./curated/", import.meta.url);
const cache = new Map();
const supportedVersions = new Set(["v1", "v2", "v3"]);

async function readCompressed(response) {
  const data = await response.arrayBuffer();
  const start = new Uint8Array(data, 0, Math.min(2, data.byteLength));
  // Some servers declare the compression, then the browser has already unpacked it.
  if (start[0] !== 0x1f || start[1] !== 0x8b) return new Response(data).json();
  if (typeof DecompressionStream === "undefined") {
    throw new Error("This browser cannot unpack the v3 puzzles (no DecompressionStream). " +
      "Please update it.");
  }
  const unpacked = new Blob([data]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(unpacked).json();
}

function readJSON(path) {
  if (!cache.has(path)) {
    const request = fetch(new URL(path, root)).then(async response => {
      if (!response.ok) throw new Error("Puzzle request failed (" + response.status + "): " + path);
      return path.endsWith(".gz") ? readCompressed(response) : response.json();
    });
    cache.set(path, request);
    request.catch(() => { if (cache.get(path) === request) cache.delete(path); });
  }
  return cache.get(path);
}

export async function getMetadata(version = "v1") {
  if (!supportedVersions.has(version)) throw new RangeError("Unknown puzzle bank version");
  const metadata = await readJSON(version + "/metadata.json");
  if (metadata?.schema_version !== 1 || !Array.isArray(metadata.difficulties) ||
      !metadata.sizes || typeof metadata.sizes !== "object" ||
      metadata.curated_version !== version) {
    throw new Error("Invalid puzzle metadata");
  }
  return metadata;
}

function parsePuzzleId(puzzleId) {
  // The final component is the original record ID and may itself contain colons.
  const match = typeof puzzleId === "string" &&
    /^([^:]+):([4-9]):([a-z0-9_]+):(.+)$/.exec(puzzleId);
  if (!match || !supportedVersions.has(match[1])) {
    throw new RangeError("Invalid or unsupported puzzle ID");
  }
  return { version: match[1], size: Number(match[2]),
    difficulty: match[3], originalId: match[4] };
}

async function readShard(metadata, size, difficulty) {
  const count = metadata.sizes[String(size)]?.[difficulty] ?? 0;
  if (!Number.isSafeInteger(count) || count < 0) {
    throw new Error("Invalid puzzle count");
  }
  if (!count) {
    throw new RangeError("No curated puzzles for this size and difficulty");
  }
  const extension = metadata.curated_version === "v3" ? ".json.gz" : ".json";
  const shard = await readJSON(
    metadata.curated_version + "/" + size + "/" + difficulty + extension);
  if (shard?.size !== size || shard?.difficulty !== difficulty ||
      !Array.isArray(shard.puzzles) || shard.puzzles.length !== count ||
      shard.curated_version !== metadata.curated_version) {
    throw new Error("Curated shard does not match metadata");
  }
  return shard;
}

function completePuzzle(shard, puzzle) {
  const { size, difficulty } = shard;
  // Copies, so that callers may change them without changing the cached shard.
  const values = {};
  for (const [field, length] of [
    ["clues", 4 * size], ["givens", size ** 2], ["canonical_solution", size ** 2]]) {
    const stored = puzzle?.[field];
    if (!Array.isArray(stored) || stored.length !== length) {
      throw new Error("Invalid curated puzzle record");
    }
    values[field] = [...stored];
  }
  if (typeof puzzle.id !== "string" || !puzzle.id) {
    throw new Error("Invalid curated puzzle record");
  }
  return {
    ...puzzle,
    ...values,
    puzzle_id: shard.curated_version + ":" + size + ":" + difficulty + ":" + puzzle.id,
    size,
    difficulty,
    curated_version: shard.curated_version,
    schema_version: shard.schema_version,
    source_bank: shard.source_bank,
    difficulty_policy: shard.difficulty_policy,
  };
}

/**
 * Choose uniformly from matching curated puzzles (with replacement).
 * Specify size, difficulty, both, or neither. Only the selected shard is
 * downloaded; successful fetches and in-flight requests are cached.
 */
export async function getRandomPuzzle({ size, difficulty, version = "v1" } = {}) {
  if (size !== undefined && (!Number.isInteger(size) || size < 4 || size > 9)) {
    throw new RangeError("size must be an integer from 4 to 9");
  }
  const metadata = await getMetadata(version);
  if (difficulty !== undefined && !metadata.difficulties.includes(difficulty)) {
    throw new RangeError("Unknown difficulty");
  }
  const choices = [];
  let total = 0;
  for (const [sizeText, levels] of Object.entries(metadata.sizes)) {
    if (size !== undefined && Number(sizeText) !== size) continue;
    for (const level of metadata.difficulties) {
      if (difficulty !== undefined && level !== difficulty) continue;
      const count = levels[level];
      if (!Number.isSafeInteger(count) || count < 0) throw new Error("Invalid puzzle count");
      if (count) {
        total += count;
        choices.push({ size: Number(sizeText), difficulty: level, cumulative: total });
      }
    }
  }
  if (!total) throw new RangeError("No curated puzzles for the requested filters");
  const ticket = Math.floor(Math.random() * total);
  const selected = choices.find(choice => ticket < choice.cumulative);
  const shard = await readShard(metadata, selected.size, selected.difficulty);
  return completePuzzle(shard, shard.puzzles[Math.floor(Math.random() * shard.puzzles.length)]);
}

/** Read a zero-based position within one size/difficulty shard. */
export async function getPuzzleByIndex({ version = "v1", size, difficulty, index } = {}) {
  if (!Number.isInteger(size) || size < 4 || size > 9) {
    throw new RangeError("size must be an integer from 4 to 9");
  }
  const metadata = await getMetadata(version);
  if (!metadata.difficulties.includes(difficulty)) throw new RangeError("Unknown difficulty");
  const count = metadata.sizes[size]?.[difficulty] ?? 0;
  if (!Number.isSafeInteger(index) || index < 0 || index >= count) {
    throw new RangeError("Puzzle index out of range");
  }
  const shard = await readShard(metadata, size, difficulty);
  return completePuzzle(shard, shard.puzzles[index]);
}

/**
 * Resolve a version-tagged puzzle ID using only its size/difficulty shard.
 * Example: v1:7:extreme_plus:s7-00001-p001:sample_abc123
 */
export async function getPuzzleById(puzzleId) {
  const parsed = parsePuzzleId(puzzleId);
  const metadata = await getMetadata(parsed.version);
  if (parsed.version !== metadata.curated_version ||
      !metadata.difficulties.includes(parsed.difficulty)) {
    throw new RangeError("Invalid or unsupported puzzle ID");
  }
  const shard = await readShard(metadata, parsed.size, parsed.difficulty);
  const puzzle = shard.puzzles.find(entry => entry.id === parsed.originalId);
  if (!puzzle) throw new RangeError("Puzzle ID not found");
  return completePuzzle(shard, puzzle);
}
