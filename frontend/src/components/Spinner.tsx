import clsx from 'clsx'

export default function Spinner({ className }: { className?: string }) {
  return (
    <div className={clsx('w-5 h-5 border-2 border-ink-500 border-t-teal rounded-full animate-spin', className)} />
  )
}
