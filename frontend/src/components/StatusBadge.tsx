import clsx from 'clsx'

type Status = string

const STATUS_MAP: Record<string, string> = {
  pending:    'badge-gray',
  parsing:    'badge-azure',
  parsed:     'badge-azure',
  cleaning:   'badge-gold',
  cleaned:    'badge-teal',
  done:       'badge-teal',
  running:    'badge-azure',
  error:      'badge-crimson',
  high:       'badge-crimson',
  medium:     'badge-gold',
  low:        'badge-gray',
  approved:   'badge-teal',
  rejected:   'badge-crimson',
  generating: 'badge-azure',
}

interface Props {
  status: Status
  className?: string
}

export default function StatusBadge({ status, className }: Props) {
  const cls = STATUS_MAP[status] ?? 'badge-gray'
  return (
    <span className={clsx('badge', cls, className)}>
      {status}
    </span>
  )
}
