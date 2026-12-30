const waves = [
  [.92, .38, 4.1, .056, .42],
  [-.30, .94, 2.6, .028, .39],
  [.81, -.59, 1.36, .014, .34],
  [.23, .97, .81, .009, .29],
].map(([x, z, length, amplitude, steepness]) => {
  const magnitude = Math.hypot(x, z)
  return { x: x / magnitude, z: z / magnitude, length, amplitude, steepness }
})

export const gerstnerCalls = waves.map(({ x, z, length, amplitude, steepness }) =>
  `gerstner(p, dx, dz, ground, vec2(${x}, ${z}), ${length}, ${amplitude}, ${steepness});`,
).join('\n')

