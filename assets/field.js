// Each source is a field of samples from one of the three 300° sectors.
// Their final coordinates come from the master artwork, in its 200-unit viewBox.
function createField(canvas, mark) {
  const ctx = canvas.getContext('2d');
  if (!ctx) return () => {};
  const clamp = n => Math.max(0, Math.min(1, n));
  const color = getComputedStyle(canvas).getPropertyValue('--brand-ice-signal');
  let seed = 472;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const points = [];
  for (let part = 0; part < 3; part++) {
    const rotation = part * 2 * Math.PI / 3;
    for (let n = 0; n < 4800; n++) {
      const angle = rotation + Math.PI * (2 + random() * 5) / 3;
      const r = Math.sqrt(random());
      const dx = r * Math.cos(angle);
      const dy = r * Math.sin(angle);
      const u = random();
      const v = random();
      const density = (v - .5) * 2;
      const wave = Math.sin(u * 8 + v * 1.6) * .104 + Math.sin(u * 16 + part) * .034;
      const offset = wave + density * (.105 + .073 * Math.cos(u * 12)) + (random() - .5) * .028;
      points.push({
        part, u, offset,
        x: 100 + Math.sin(rotation) * 63.50853 + dx * 31,
        y: 115.877132 - Math.cos(rotation) * 63.50853 + dy * 31,
        drift: Math.sin(u * 10 + part) * .025 + (random() - .5) * .012,
        size: .82 + random() ** 3 * 2.18,
        alpha: Math.sin(u * Math.PI) * (.25 + random() * .73) * (1 - density ** 2)
      });
    }
  }

  // Cache both ends of each path. Visibility at the edges belongs to the
  // opening field, so dots don't blink as they move through the centre.
  let w, h, ratio, side, lastGather, lastWave;
  function resize() {
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    ratio = Math.min(devicePixelRatio, 2);
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    ctx.scale(ratio, ratio);
    ctx.fillStyle = color;
    side = mark.offsetWidth;
    const top = mark.offsetTop - side / 2;
    const narrow = w < 721;
    const center = Math.min(w * .80, h);
    for (const p of points) {
      const upper = p.part === 0;
      const right = p.part === 1;
      const x = upper ? w * p.u : (right ? w : 0) + (right ? -1 : 1) *
        (w * (narrow ? .04 : .105) + p.offset * center);
      const y = upper ? h * (.10 + p.offset * .46) : h * (.06 + p.u * .98);
      const rail = Math.abs(x / w - .5);
      const clear = clamp(Math.max((rail - (narrow ? .38 : .24)) * 7, (.27 - y / h) * 9));
      const fade = clamp((y / h - .056) * 13) * clamp((.97 - y / h) * 10);
      p.startAlpha = p.alpha * clear * fade;
      p.width = p.size * (narrow ? .7 : 1);
      p.x0 = x;
      p.y0 = y;
      p.dx = (w - side) / 2 + p.x * side / 200 - p.width / 2 - x;
      p.dy = top + p.y * side / 200 - p.width / 2 - y;
      // The sides rise before turning in. The upper stream stays in view.
      p.bowX = upper ? 0 : -.24 * p.dx;
      p.bowY = (upper ? 0 : -.09 * h) + center * p.drift;
      // Neighbouring dots share a gentle travelling wave along each stream.
      const phase = (upper ? Math.abs(p.u - .5) * 2 : 1 - p.u) * 7 + p.offset * 3;
      const reach = Math.min(24, Math.max(13, center * .036)) * (.65 + p.width * .3);
      p.phase = phase;
      p.sine = Math.sin(phase) * reach;
      p.cosine = Math.cos(phase) * reach;
    }
  }

  return function draw(gather, wave = 0) {
    if (w !== canvas.clientWidth || h !== canvas.clientHeight ||
        side !== mark.offsetWidth || ratio !== Math.min(devicePixelRatio, 2)) {
      resize();
    } else if (lastGather === gather && lastWave === wave) return;
    lastGather = gather;
    lastWave = wave;
    ctx.clearRect(0, 0, w, h);
    const arc = 4 * gather * (1 - gather);
    const focus = gather ** 4;
    const damp = (1 - gather) ** 2;
    const amp = wave > 0 ? Math.min(1, wave * 8) * damp : 0;
    const angle = wave * Math.PI * 2;
    const sin = amp * Math.sin(angle);
    const cos = amp * Math.cos(angle);
    for (const p of points) {
      const across = p.sine * cos - p.cosine * sin;
      const along = (p.cosine * cos + p.sine * sin) * .6;
      const x = p.x0 + p.dx * gather + arc * p.bowX +
        (p.part === 0 ? along : p.part === 1 ? -across : across);
      const y = p.y0 + p.dy * gather + arc * p.bowY + (p.part === 0 ? across : along);
      const pulse = 1 - amp * .26 * (.5 - .5 * Math.sin(p.phase + angle));
      ctx.globalAlpha = (p.startAlpha + (.85 - p.startAlpha) * focus) * pulse;
      ctx.fillRect(x, y, p.width, p.width);
    }
  };
}
