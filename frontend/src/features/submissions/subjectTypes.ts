export const SUBJECT_TYPES = [
  { id: 'new-plans', label: 'neue Erstellung' },
  { id: 'revision', label: 'Revision' },
  { id: 'approval', label: 'Freigabe' },
] as const

export const DEFAULT_SUBJECT = SUBJECT_TYPES[1].label

// Keep older submissions readable without rewriting their stored subjects.
export function displaySubject(subject: string) {
  return subject.replace(/^neue Bewehrungspläne(?=$|[\s:–—-])/i, SUBJECT_TYPES[0].label)
}

// The complete subject travels with the submission, including duplicates and exports.
export function subjectType(subject: string) {
  const text = subject.toLowerCase()
  return SUBJECT_TYPES.find(({ label }) =>
    text.startsWith(label.toLowerCase()) && /^(?:$|[\s:–—-])/.test(text.slice(label.length)),
  )
}
