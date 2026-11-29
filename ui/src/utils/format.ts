// Shows an ISO timestamp from the API (for example 2026-11-29T16:01:41.962156Z) in the viewer's own time zone
// as a short readable date and time. Text that is not a date is returned unchanged.
export function formatDateTime(iso: string, locale?: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString(locale, { dateStyle: 'medium', timeStyle: 'short' })
}
