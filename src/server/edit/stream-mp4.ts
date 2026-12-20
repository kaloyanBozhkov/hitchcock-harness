// The bytes of the phone's cut stream (stream.ts): a piece is encoded by ffmpeg as a fragmented MP4 whose
// time starts at 0; here it is split into its init part (ftyp + moov: the codec, the same for every piece made with the
// same settings) and its media part (moof + mdat pairs), and, when it is served, its media part has its decode times
// (every tfdt box) moved to where the piece sits in the cut. So a piece made once is used wherever it lands, and the
// stream's clock runs on without a break across pieces (no EXT-X-DISCONTINUITY, which would also have to be matched
// in the sound's playlist). Pure: no files, no processes.

interface Box { type: string; start: number; size: number; header: number }

/** The boxes at one level of `b` between `from` and `to`. A size of 0 runs to the end; 1 is a 64-bit size. */
export function boxes(b: Uint8Array, from = 0, to = b.length): Box[] {
  const v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  const out: Box[] = [];
  let p = from;
  while (p + 8 <= to) {
    let size = v.getUint32(p);
    const type = String.fromCharCode(b[p + 4], b[p + 5], b[p + 6], b[p + 7]);
    let header = 8;
    if (size === 1) {
      if (p + 16 > to) break;
      size = Number(v.getBigUint64(p + 8));
      header = 16;
    } else if (size === 0) size = to - p;
    if (size < header || p + size > to) throw new Error(`a broken ${type} box at byte ${p}`);
    out.push({ type, start: p, size, header });
    p += size;
  }
  return out;
}

/** A fragmented MP4 split: `init` (ftyp + moov), `media` (the moof/mdat pairs, in order); anything else (mfra, free,
 *  sidx) is dropped. */
export function splitFragmented(b: Uint8Array): { init: Uint8Array; media: Uint8Array } {
  const top = boxes(b);
  const pick = (types: string[]) => {
    const parts = top.filter((x) => types.includes(x.type));
    const out = new Uint8Array(parts.reduce((n, x) => n + x.size, 0));
    let p = 0;
    for (const x of parts) { out.set(b.subarray(x.start, x.start + x.size), p); p += x.size; }
    return out;
  };
  if (!top.some((x) => x.type === 'moov') || !top.some((x) => x.type === 'moof')) throw new Error('not a fragmented MP4 (no moov or no moof)');
  return { init: pick(['ftyp', 'moov']), media: pick(['moof', 'mdat']) };
}

/** A copy of a media part with every fragment's decode time (moof > traf > tfdt) moved by `add` (in the track's
 *  timescale). */
export function shiftDecodeTimes(media: Uint8Array, add: number): Uint8Array {
  const out = new Uint8Array(media);
  if (!add) return out;
  const v = new DataView(out.buffer, out.byteOffset, out.byteLength);
  for (const moof of boxes(out).filter((x) => x.type === 'moof')) {
    for (const traf of boxes(out, moof.start + moof.header, moof.start + moof.size).filter((x) => x.type === 'traf')) {
      for (const tfdt of boxes(out, traf.start + traf.header, traf.start + traf.size).filter((x) => x.type === 'tfdt')) {
        const p = tfdt.start + tfdt.header;
        if (out[p] === 1) v.setBigUint64(p + 4, v.getBigUint64(p + 4) + BigInt(add));
        else {
          const t = v.getUint32(p + 4) + add;
          if (t > 0xffffffff) throw new Error('a decode time past 32 bits in a version 0 tfdt');
          v.setUint32(p + 4, t);
        }
      }
    }
  }
  return out;
}

/** The decode times of a media part's fragments (for the checks). */
export function decodeTimes(media: Uint8Array): number[] {
  const v = new DataView(media.buffer, media.byteOffset, media.byteLength);
  const out: number[] = [];
  for (const moof of boxes(media).filter((x) => x.type === 'moof')) {
    for (const traf of boxes(media, moof.start + moof.header, moof.start + moof.size).filter((x) => x.type === 'traf')) {
      for (const tfdt of boxes(media, traf.start + traf.header, traf.start + traf.size).filter((x) => x.type === 'tfdt')) {
        const p = tfdt.start + tfdt.header;
        out.push(media[p] === 1 ? Number(v.getBigUint64(p + 4)) : v.getUint32(p + 4));
      }
    }
  }
  return out;
}

/** The RFC 6381 name of the H.264 stream an init part holds ("avc1.64001f"), from its avcC box. */
export function avcCodec(init: Uint8Array): string | undefined {
  // the avcC box is deep in moov > trak > mdia > minf > stbl > stsd > avc1; its bytes are searched for directly
  for (let p = 4; p + 8 < init.length; p++) {
    if (init[p] === 0x61 && init[p + 1] === 0x76 && init[p + 2] === 0x63 && init[p + 3] === 0x43) {
      const hex = (n: number) => n.toString(16).padStart(2, '0');
      return `avc1.${hex(init[p + 5])}${hex(init[p + 6])}${hex(init[p + 7])}`;
    }
  }
  return undefined;
}

/** The encoder delay of ffmpeg's AAC encoder: 1024 silent samples before the first real one. */
export const AAC_PRIMING = 1024;

/** A copy of a fragmented MP4's head with its edit list starting the media at `mediaTime` (in the track's timescale),
 *  so a player skips the encoder's priming samples. ffmpeg's HLS muxer writes the edit list of a fragmented AAC track
 *  with a start of 0: played as it is, the sound runs 1024 samples (21 ms) late. Only the first track's first edit is
 *  changed, in place (the same size). */
export function setEditStart(file: Uint8Array, mediaTime: number): Uint8Array {
  const out = new Uint8Array(file);
  const v = new DataView(out.buffer, out.byteOffset, out.byteLength);
  const moov = boxes(out).find((x) => x.type === 'moov');
  if (!moov) throw new Error('no moov');
  const into = (b: { start: number; size: number; header: number }, type: string) => boxes(out, b.start + b.header, b.start + b.size).find((x) => x.type === type);
  const trak = into(moov, 'trak');
  const edts = trak && into(trak, 'edts');
  const elst = edts && into(edts, 'elst');
  if (!elst) throw new Error('no edit list');
  const p = elst.start + elst.header;
  const version = out[p];
  if (v.getUint32(p + 4) < 1) throw new Error('an empty edit list');
  if (version === 1) v.setBigInt64(p + 8 + 8, BigInt(mediaTime));
  else v.setInt32(p + 8 + 4, mediaTime);
  return out;
}
