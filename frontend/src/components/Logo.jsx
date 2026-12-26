export default function Logo({ compact }) {
  return (
    <span className="flex items-center gap-2.5 font-semibold tracking-tight">
      <img src="/favicon.svg" alt="" className="h-7 w-7 shrink-0" />
      <span className={compact ? 'sr-only' : 'whitespace-nowrap text-[15px]'}>Interview Prep</span>
    </span>
  )
}
