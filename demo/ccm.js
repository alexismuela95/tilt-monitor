// AES-CCM with a key of 16 bytes, a nonce of 13 and a seal of 8: the same calculation as station/message.py.
// It is here because browsers do not include this mode. It is for the demo, not for real keys.
"use strict";
const SBOX = (() => {
  const box = new Uint8Array(256);
  let p = 1, q = 1;
  do {
    p = p ^ (p << 1 & 255) ^ (p & 128 ? 27 : 0);
    q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 255;
    if (q & 128) q ^= 9;
    const r = n => (q << n | q >> 8 - n) & 255;
    box[p] = q ^ r(1) ^ r(2) ^ r(3) ^ r(4) ^ 99;
  } while (p !== 1);
  box[0] = 99;
  return box;
})();
const double = v => (v << 1 ^ (v & 128 ? 27 : 0)) & 255;

function roundKeys(key) {
  const w = [...key];
  for (let i = 16, c = 1; i < 176; i += 4) {
    let t = w.slice(i - 4, i);
    if (i % 16 === 0) { t = [SBOX[t[1]] ^ c, SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]; c = double(c); }
    for (let j = 0; j < 4; j++) w.push(w[i - 16 + j] ^ t[j]);
  }
  return w;
}

function aes(keys, block) {
  let s = block.map((v, i) => v ^ keys[i]);
  for (let round = 1; round <= 10; round++) {
    const t = s.map((_, i) => SBOX[s[(i + 4 * (i % 4)) % 16]]);  // substitute and shift
    s = t.map((v, i) => {
      const c = i - i % 4, next = t[c + (i + 1) % 4];
      const mixed = round === 10 ? v : v ^ double(v ^ next) ^ t[c] ^ t[c + 1] ^ t[c + 2] ^ t[c + 3];
      return mixed ^ keys[16 * round + i];
    });
  }
  return s;
}

function ccm(key, nonce, header, data, opening) {
  const keys = roundKeys(key), stream = n => aes(keys, [1, ...nonce, 0, n]);
  const mask = data.map((_, i) => stream(1 + (i >> 4))[i % 16]);
  const other = data.map((v, i) => v ^ mask[i]), plain = opening ? other : data;
  const fill = list => [...list, ...Array((16 - list.length % 16) % 16).fill(0)];
  const all = [0x59, ...nonce, 0, plain.length, ...fill([0, header.length, ...header]), ...fill(plain)];
  let x = Array(16).fill(0);
  for (let i = 0; i < all.length; i += 16) x = aes(keys, x.map((v, j) => v ^ all[i + j]));
  const first = stream(0);
  return { other, seal: x.slice(0, 8).map((v, i) => v ^ first[i]) };
}

const NONCE = header => [...header, 0, 0, 0, 0, 0, 0, 0, 0];

function encode(r, key) {
  const two = v => [v >> 8, v & 255], c = r.counter;
  const header = [r.node, c >>> 24, c >>> 16 & 255, c >>> 8 & 255, c & 255];
  const payload = [...two(Math.round(r.x * 100) + 9000), ...two(Math.round(r.y * 100) + 9000), ...two(r.battery), r.flags];
  const { other, seal } = ccm(key, NONCE(header), header, payload, false);
  return [...header, ...other, ...seal];
}

function decode(m, key) {
  const header = m.slice(0, 5), { other: d, seal } = ccm(key, NONCE(header), header, m.slice(5, 12), true);
  if (seal.some((v, i) => v !== m[12 + i])) return null;
  const two = i => d[i] * 256 + d[i + 1];
  return { node: m[0], counter: (m[1] * 2 ** 24) + (m[2] << 16) + (m[3] << 8) + m[4], x: (two(0) - 9000) / 100, y: (two(2) - 9000) / 100, battery: two(4), flags: d[6] };
}
if (typeof module !== "undefined") module.exports = { encode, decode };
