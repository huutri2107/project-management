/** Icon nét mảnh 16px, dùng màu chữ hiện tại. Thêm icon mới vào `PATHS`. */
const PATHS = {
  dashboard: 'M2 2h4.7v4.7H2zM9.3 2H14v4.7H9.3zM2 9.3h4.7V14H2zM9.3 9.3H14V14H9.3z',
  sidebar: 'M2.5 2.5h11a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1zM6 2.5v11',
  insights: 'M2 13.5V9m6 4.5V2.5m6 11V6',
  layers: 'M1.5 5 8 1.8 14.5 5 8 8.2zM1.5 8 8 11.2 14.5 8M1.5 11 8 14.2 14.5 11',
  timeline: 'M1.5 2.5h7v2h-7zM6.5 7h8v2h-8zM3.5 11.5h6v2h-6z',
  folder: 'M2 4.5a1 1 0 0 1 1-1h3.2l1.5 1.7H13a1 1 0 0 1 1 1v5.8a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1z',
  upload: 'M8 10V2.5M5 5.2 8 2.3l3 2.9M2.5 10v2.5a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1V10',
  download: 'M8 2.5V10M5 7.3 8 10.2l3-2.9M2.5 10v2.5a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1V10',
  send: 'M14 2 7 9M14 2 9.500 14 7 9 2 6.500z',
  drawing: 'M4 1.8h5.5L12.5 5v9.2H4zM9 2v3.5h3.5M6 8.5h4.5M6 11h4.5',
  copy: 'M5 5V2.5h8.5V12H11M2.5 5H11v8.5H2.5z',
  search: 'M7 12a5 5 0 1 0 0-10 5 5 0 0 0 0 10zM10.7 10.7 14 14',
  check: 'M3 8.5 6.5 12 13 4.5',
  alert: 'M8 2.2 14.5 13.5h-13zM8 6.5v3M8 11.5v.2',
  info: 'M8 14.2A6.2 6.2 0 1 0 8 1.8a6.2 6.2 0 0 0 0 12.4zM8 7.2v3.8M8 4.9v.2',
  plus: 'M8 3v10M3 8h10',
  close: 'M4 4l8 8M12 4l-8 8',
  left: 'M10 3.5 5.5 8l4.5 4.5',
  right: 'M6 3.5 10.5 8 6 12.5',
  down: 'M4 6.5 8 10.5l4-4',
  up: 'M4 9.5 8 5.5l4 4',
  print: 'M4.5 6V2h7v4M4.5 11.5h-2V6h11v5.5h-2M4.5 9.5h7V14h-7z',
  table: 'M2 3h12v10H2zM2 6.500h12M2 9.800h12M6.500 6.500V13',
  trash: 'M2.500 4.500h11M6 4.500V3h4v1.500M4 4.500l.700 9h6.600l.700-9M6.500 7v4M9.500 7v4',
  clock: 'M14.25 8a6.25 6.25 0 1 1-12.5 0 6.25 6.25 0 1 1 12.5 0zM8 4.5V8l2.5 1.5',
  timer: 'M13.5 9.25a5.5 5.5 0 1 1-11 0 5.5 5.5 0 1 1 11 0zM8 9.25l2.25-2.5M6 1.25h4M8 1.25v2.5m4 1.5 1.5-1.5',
  calendar: 'M2.5 4h11v10h-11zM2.5 7h11M5.5 2v3.500M10.500 2v3.500',
  pencil: 'M11 2.5 13.5 5 5.5 13H3v-2.5zM9.5 4 12 6.5',
  eyeOff: 'M2 2l12 12M6.4 3.7 8 3.5c4 0 6.5 4.5 6.5 4.5s-.6 1.1-1.8 2.2M4 4.9A12 12 0 0 0 1.5 8S4 12.5 8 12.5c1.2 0 2.3-.4 3.2-1M6.7 6.7a1.8 1.8 0 0 0 2.6 2.6',
  eye: 'M1.5 8s2.5-4.5 6.5-4.5S14.5 8 14.5 8 12 12.500 8 12.500 1.5 8 1.5 8zM8 9.8a1.8 1.8 0 1 0 0-3.6 1.8 1.8 0 0 0 0 3.6z',
  approved: 'M8 14.2A6.2 6.2 0 1 0 8 1.8a6.2 6.2 0 0 0 0 12.4zM5.3 8.2l1.9 1.9 3.5-3.8',
  monitor: 'M2 3h12v8H2zM6 14h4M8 11v3',
  truck: 'M1.5 4h8v7h-8zM9.5 6.5h3l2 2.500v2h-5M4.5 12.800a1.3 1.3 0 1 0 0-2.600 1.3 1.3 0 0 0 0 2.600zM11.5 12.800a1.3 1.3 0 1 0 0-2.600 1.3 1.3 0 0 0 0 2.600z',
  mail: 'M2 3.5h12v9H2zM2.3 4 8 8.800 13.700 4',
  globe: 'M8 14.2A6.2 6.2 0 1 0 8 1.8a6.2 6.2 0 0 0 0 12.4zM1.800 8h12.400M8 1.800c1.800 1.700 2.600 3.8 2.6 6.2S9.800 12.500 8 14.200c-1.800-1.700-2.600-3.8-2.6-6.2S6.200 3.500 8 1.8z',
}

export type IconName = keyof typeof PATHS

export function Icon({ name }: { name: IconName }) {
  return (
    <svg
      className="icon"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.4"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={PATHS[name]} />
    </svg>
  )
}
