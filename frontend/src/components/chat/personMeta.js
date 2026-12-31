/** "Siswa · XI RPL 1", atau hanya perannya. */
export function personMeta(person) {
  return person.classroom_name
    ? `${person.role_display} · ${person.classroom_name}`
    : person.role_display
}
