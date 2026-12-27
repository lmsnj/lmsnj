// Keadaan media interaktif bagi siswa, dari progres materi (materials/progress.py).
const ORDER = { ongoing: 0, new: 1, done: 2, locked: 3 }

export function mediaState(material) {
  const progress = material.progress
  if (progress?.locked) return 'locked'
  if (progress?.checks?.find((check) => check.key === 'media')?.done || progress?.completed) {
    return 'done'
  }
  return progress?.opened ? 'ongoing' : 'new'
}

/** Media interaktif saja, yang sedang dikerjakan lebih dulu, yang terkunci paling akhir. */
export const mediaCards = (materials) =>
  materials
    .filter((material) => material.material_type === 'media')
    .map((material) => ({ material, state: mediaState(material) }))
    .sort((a, b) => ORDER[a.state] - ORDER[b.state])
