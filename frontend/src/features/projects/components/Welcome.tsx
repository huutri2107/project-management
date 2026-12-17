import { Link } from 'react-router'

import { Icon, type IconName } from '../../../shared/components/Icon'

const STEPS: { icon: IconName; title: string; text: string }[] = [
  {
    icon: 'upload',
    title: 'Add the Planliste file',
    text: 'The app reads the Projekt ID, the drawing list and the submissions already in the file.',
  },
  {
    icon: 'check',
    title: 'Check, then confirm',
    text: 'Compare the drawing count with your file. Nothing is saved until you confirm.',
  },
  {
    icon: 'print',
    title: 'Create a submission and print',
    text: 'Pick a day, tick the drawings, save, then print the Planliste.',
  },
]

/** Lần đầu mở app, chưa có dự án nào: dẫn tới màn hình nạp file. */
export function Welcome() {
  return (
    <section className="welcome panel">
      <h2>Start with your first project</h2>
      <p>Each project is created once, from its Planliste Excel file.</p>
      <ol>
        {STEPS.map((step) => (
          <li key={step.title}>
            <span className="icon-tile">
              <Icon name={step.icon} />
            </span>
            <strong>{step.title}</strong>
            <span>{step.text}</span>
          </li>
        ))}
      </ol>
      <Link className="btn primary large" to="/project-management/nap-file">
        <Icon name="plus" />
        Add project
      </Link>
    </section>
  )
}
