// Browser equivalents of signflow/alphabet.py and signflow/words.py.
function shape(hand, flip) {
  const local = hand.map(([x, y, z]) => [
    (x - hand[0][0]) * (flip ? -1 : 1),
    (y - hand[0][1]) * 0.75,
    (z - hand[0][2]) * 0.45,
  ]);
  const scale = Math.max(
    0.01,
    [5, 9, 13, 17].reduce((s, i) => s + Math.hypot(...local[i]), 0) / 4,
  );
  return { points: local.map((p) => p.map((v) => v / scale)), scale };
}
export function letter(hands, bank, labels) {
  if (!hands.length) return "";
  const queries = [false, true].map((flip) => {
    const ordered = [...hands].sort(
      (a, b) => (a[0][0] - b[0][0]) * (flip ? -1 : 1),
    );
    const shapes = ordered.map((h) => shape(h, flip)),
      q = shapes.flatMap((s) => s.points.flat());
    if (hands.length === 2) {
      const [a, b] = ordered.map((h) => h[0]),
        scale = (shapes[0].scale + shapes[1].scale) / 2;
      q.push(Math.abs(b[0] - a[0]) / scale, ((b[1] - a[1]) * 0.75) / scale);
    }
    return q;
  });
  const scores = labels
    .map((name, i) => {
      let best = Infinity;
      for (const q of queries) {
        let sum = 0;
        for (let j = 0; j < q.length; j++)
          sum += (bank[i * q.length + j] - q[j]) ** 2;
        best = Math.min(best, sum / q.length);
      }
      return { name, score: best };
    })
    .sort((a, b) => a.score - b.score)
    .slice(0, 5);
  if (scores.reduce((s, x) => s + x.score, 0) > 0.325) return "";
  return (
    scores.find((x) => scores.filter((y) => x.name === y.name).length >= 4)
      ?.name || ""
  );
}
function motion(frames, flip) {
  let rows = frames.map((hands) => {
    const [a, b] = hands,
      p = shape(a, flip).points;
    const offset = b
      ? [(b[0][0] - a[0][0]) * 3 * (flip ? -1 : 1), (b[0][1] - a[0][1]) * 3]
      : [0, 0];
    return [
      ...[4, 8, 12, 16, 20, 5, 17].flatMap((i) => p[i].slice(0, 2)),
      ...offset,
      a[0][0] * (flip ? -1 : 1),
      a[0][1],
      a[0][1] * 5,
    ];
  });
  const active = rows.filter((r) => r[17] < 0.66);
  if (active.length >= 3) rows = active;
  for (const j of [16, 17]) {
    const mean = rows.reduce((sum, r) => sum + r[j], 0) / rows.length;
    for (const row of rows) row[j] = (row[j] - mean) * 7;
  }
  return Array.from({ length: 16 }, (_, i) => {
    const t = (i * (rows.length - 1)) / 15,
      lo = Math.floor(t),
      hi = Math.ceil(t);
    return rows[lo].map((v, j) => v + (rows[hi][j] - v) * (t - lo));
  });
}
export function word(frames, bank, labels) {
  if (frames.length < 5) return "";
  const height = (h) => h.reduce((s, p) => s + p[1], 0);
  const ordered = frames.map((frame) =>
    [...frame].sort((a, b) => height(a) - height(b)),
  );
  const queries = [motion(ordered, false), motion(ordered, true)];
  const scores = new Map();
  const left = new Float64Array(16),
    right = new Float64Array(16);
  labels.forEach((name, n) => {
    for (const query of queries) {
      left.fill(Infinity);
      right.fill(Infinity);
      for (let i = 0; i < 16; i++)
        for (let j = Math.max(0, i - 2); j <= Math.min(15, i + 2); j++) {
          let cost = 0;
          for (let k = 0; k < 19; k++)
            cost += Math.abs(bank[(n * 16 + i) * 19 + k] - query[j][k]);
          left[i] = Math.min(left[i], cost);
          right[j] = Math.min(right[j], cost);
        }
      let sum = 0;
      for (let i = 0; i < 16; i++) sum += left[i] + right[i];
      scores.set(name, Math.min(scores.get(name) ?? Infinity, sum / (32 * 19)));
    }
  });
  const [best, next] = [...scores].sort((a, b) => a[1] - b[1]);
  return best[1] <= 0.32 && best[1] <= 0.94 * next[1] ? best[0] : "";
}
