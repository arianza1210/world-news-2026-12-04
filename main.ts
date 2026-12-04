#!/usr/bin/env node
/**
 * make.fun entry runner: copies the drawn entry.png into MAKEFUN_OUTPUT_DIR.
 *
 * It refuses to publish anything that the make.fun gate would refuse:
 *   - not a PNG by its first bytes,
 *   - larger than 1 MiB (1048576 bytes),
 *   - wider or taller than 1024 px,
 *   - a broken file: any chunk with a bad CRC, or no IEND chunk.
 * Every check is done on the real bytes; a failure exits non-zero with the
 * reason, so a bad image never reaches the gate.
 */
import { createHash } from "node:crypto";
import { copyFileSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const MAX_BYTES = 1048576;
const MAX_SIDE = 1024;
const SIG = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

const TABLE = new Int32Array(256);
for (let n = 0; n < 256; n++) {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  TABLE[n] = c;
}

function crc32(buf: Buffer): number {
  let c = -1;
  for (let i = 0; i < buf.length; i++) c = TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ -1) >>> 0;
}

function fail(message: string): never {
  console.error(`entry rejected: ${message}`);
  process.exit(1);
}

function inspectPng(buf: Buffer): { width: number; height: number; chunks: number } {
  if (buf.length < 8 || !buf.subarray(0, 8).equals(SIG)) fail("first bytes are not a PNG signature");
  let offset = 8;
  let chunks = 0;
  let width = 0;
  let height = 0;
  let sawEnd = false;
  while (offset + 12 <= buf.length) {
    const length = buf.readUInt32BE(offset);
    const type = buf.toString("ascii", offset + 4, offset + 8);
    const bodyEnd = offset + 8 + length;
    if (bodyEnd + 4 > buf.length) fail(`chunk ${type} runs past the end of the file`);
    const stored = buf.readUInt32BE(bodyEnd);
    const actual = crc32(buf.subarray(offset + 4, bodyEnd));
    if (stored !== actual) fail(`chunk ${type} has a bad CRC`);
    if (chunks === 0) {
      if (type !== "IHDR") fail("first chunk is not IHDR");
      width = buf.readUInt32BE(offset + 8);
      height = buf.readUInt32BE(offset + 12);
    }
    if (type === "IEND") sawEnd = true;
    chunks += 1;
    offset = bodyEnd + 4;
  }
  if (offset !== buf.length) fail("trailing bytes after the last chunk");
  if (!sawEnd) fail("no IEND chunk");
  return { width, height, chunks };
}

const here = dirname(fileURLToPath(import.meta.url));
const source = join(here, "entry.png");
const outDir = resolve(process.env.MAKEFUN_OUTPUT_DIR ?? join(here, "out"));

const bytes = readFileSync(source);
if (bytes.length > MAX_BYTES) fail(`${bytes.length} bytes is over the 1 MiB limit`);
const { width, height, chunks } = inspectPng(bytes);
if (width > MAX_SIDE || height > MAX_SIDE) fail(`${width}x${height} is over 1024x1024`);

mkdirSync(outDir, { recursive: true });
const target = join(outDir, "entry.png");
copyFileSync(source, target);

const written = statSync(target).size;
if (written !== bytes.length) fail(`copy is ${written} bytes, source is ${bytes.length}`);
const sha = createHash("sha256").update(bytes).digest("hex");
console.log(
  `entry.png copied to ${target} — ${width}x${height}, ${written} bytes, ` +
    `${chunks} PNG chunks verified, sha256 ${sha.slice(0, 16)}`,
);
