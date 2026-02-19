import clsx from 'clsx'

interface Props {
  score: number | null
  size?: 'sm' | 'md' | 'lg'
}

export default function QualityScore({ score, size = 'md' }: Props) {
  if (score === null || score === undefined) {
    return <span className="badge badge-gray">N/A</span>
  }

  const color = score >= 85 ? 'text-teal' : score >= 70 ? 'text-gold' : score >= 50 ? 'text-azure' : 'text-crimson'
  const sizeClass = size === 'sm' ? 'text-sm' : size === 'lg' ? 'text-3xl font-bold' : 'text-xl font-semibold'

  return (
    <div className="inline-flex items-baseline gap-1">
      <span className={clsx('font-mono', color, sizeClass)}>{score.toFixed(1)}</span>
      <span className="text-ink-300 text-xs font-mono">/100</span>
    </div>
  )
}
