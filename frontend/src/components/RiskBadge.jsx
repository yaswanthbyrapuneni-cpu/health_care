export default function RiskBadge({ level }) {
  const styles = {
    High: 'bg-red-500/20 text-red-400 border-red-500/40',
    Medium: 'bg-amber-500/20 text-amber-400 border-amber-500/40',
    Low: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/40',
  }
  const dots = {
    High: 'bg-red-400',
    Medium: 'bg-amber-400',
    Low: 'bg-emerald-400',
  }
  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-semibold border ${styles[level] || styles.Low}`}>
      <span className={`w-2 h-2 rounded-full ${dots[level] || dots.Low} animate-pulse`} />
      {level} Risk
    </span>
  )
}
