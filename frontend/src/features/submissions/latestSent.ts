import type { Submission } from './api/submissions'

// Use Timeline's definition of past, including hidden bars and today's Done submissions.
export function latestSentByProject(submissions: Submission[], isPast: (s: Submission) => boolean) {
  const latest = new Map<string, Submission>()
  for (const submission of submissions) {
    if (!isPast(submission)) continue
    const previous = latest.get(submission.project_id)
    if (!previous || submission.submission_date > previous.submission_date ||
        (submission.submission_date === previous.submission_date && submission.versand_nr > previous.versand_nr)) {
      latest.set(submission.project_id, submission)
    }
  }
  return latest
}
