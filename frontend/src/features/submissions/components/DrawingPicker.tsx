import { useEffect, useRef, useState, type KeyboardEvent } from 'react'

import type { ProjectDrawing } from '../../projects'
import { highlighter } from '../../../shared/components/highlight'
import { SearchInput } from '../../../shared/components/SearchInput'
import { DrawingGroup } from './DrawingGroup'
import { canRevise } from './IndexChange'
import type { NextIndexMap } from './useNextIndex'
import type { DrawingTeams } from './useDrawingTeams'

interface Props {
  assignments: DrawingTeams
  drawings: ProjectDrawing[]
  selected: Set<number>
  revised: Set<number>
  nextIndex: NextIndexMap
  disabled?: boolean
  onChange: (selected: Set<number>) => void
  onRevise: (ids: number[], revised: boolean) => void
}

const sectionOf = (drawing: ProjectDrawing) => drawing.section ?? 'No block'

/**
 * Chọn bản vẽ: tìm theo mã/tên, lọc theo block, chọn cả nhóm.
 * Bàn phím: Enter chọn kết quả đầu, ↑↓ di chuyển, R đánh dấu đã sửa; chuột: Shift+bấm chọn cả dải.
 */
export function DrawingPicker(props: Props) {
  const { drawings, selected, revised, nextIndex, disabled, onChange, onRevise } = props
  const [search, setSearch] = useState('')
  /** Block đang xem; 'selected' là chỉ các bản vẽ đã chọn; undefined là tất cả */
  const [filter, setFilter] = useState<string>()
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set())
  const searchBox = useRef<HTMLInputElement>(null)
  const list = useRef<HTMLDivElement>(null)
  /** Bản vẽ bấm lần trước, làm đầu dải khi Shift+bấm */
  const anchor = useRef<number>(undefined)
  const reviseAnchor = useRef<number>(undefined)

  useEffect(() => {
    // Dự án vừa tải xong: gõ tìm được ngay, trừ khi người dùng đang ở ô khác
    const active = document.activeElement
    if (!active || active.matches('dialog, body, button')) searchBox.current!.focus()
  }, [])

  const showSelected = filter === 'selected' && selected.size > 0
  const block = filter === 'selected' ? undefined : filter
  const terms = search.toLowerCase().split(/\s+/).filter(Boolean)
  const matches = drawings.filter((drawing) => {
    if (showSelected && !selected.has(drawing.drawing_id)) return false
    if (block && sectionOf(drawing) !== block) return false
    const text = `${drawing.drawing_code} ${drawing.drawing_name ?? ''}`.toLowerCase()
    return terms.every((term) => text.includes(term))
  })
  const groups = Map.groupBy(matches, sectionOf)
  // Đang tìm thì luôn mở nhóm để thấy kết quả
  const isOpen = (section: string) => terms.length > 0 || !collapsed.has(section)
  const visible = [...groups].flatMap(([section, items]) => (isOpen(section) ? items : []))
  const teamRows = props.assignments.multiple
    ? visible.map(d => d.drawing_id).filter(id => selected.has(id))
    : []
  const blocks = [...Map.groupBy(drawings, sectionOf)]
  const allChosen = matches.every((drawing) => selected.has(drawing.drawing_id))
  const revisable = drawings
    .filter((drawing) => selected.has(drawing.drawing_id) && canRevise(drawing))
    .map((drawing) => drawing.drawing_id)
  const allRevised = revisable.every((id) => revised.has(id))

  function select(items: ProjectDrawing[], checked: boolean) {
    const next = new Set(selected)
    for (const { drawing_id } of items) {
      if (checked) next.add(drawing_id)
      else next.delete(drawing_id)
    }
    onChange(next)
  }

  function toggle(drawing: ProjectDrawing, range: boolean) {
    const checked = !selected.has(drawing.drawing_id)
    const from = range ? visible.findIndex((d) => d.drawing_id === anchor.current) : -1
    const to = visible.indexOf(drawing)
    anchor.current = drawing.drawing_id
    select(from < 0 ? [drawing] : visible.slice(Math.min(from, to), Math.max(from, to) + 1), checked)
  }

  function revise(ids: number[], checked: boolean, range = false) {
    const id = ids[0]
    if (!range || id === undefined) {
      onRevise(ids, checked)
      if (id !== undefined) reviseAnchor.current = id
      return
    }

    const candidates = visible.filter(
      (drawing) => selected.has(drawing.drawing_id) && canRevise(drawing),
    )
    const from = candidates.findIndex((drawing) => drawing.drawing_id === reviseAnchor.current)
    const to = candidates.findIndex((drawing) => drawing.drawing_id === id)
    if (from < 0 || to < 0) {
      onRevise([id], checked)
      reviseAnchor.current = id
      return
    }
    onRevise(
      candidates.slice(Math.min(from, to), Math.max(from, to) + 1).map((drawing) => drawing.drawing_id),
      checked,
    )
  }

  function toggleOpen(section: string) {
    const next = new Set(collapsed)
    if (!next.delete(section)) next.add(section)
    setCollapsed(next)
  }

  /** Ô tick của các dòng đang hiện, theo thứ tự trên màn hình */
  const rows = () => [...list.current!.querySelectorAll<HTMLInputElement>('input[data-row]')]

  function handleSearchKey(event: KeyboardEvent) {
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      rows()[0]?.focus()
    } else if (event.key === 'Enter' && !event.ctrlKey && !event.metaKey) {
      event.preventDefault()
      const first = visible[0]
      if (terms.length === 0 || !first) return
      toggle(first, false)
      // Bôi đen chữ đang tìm: gõ tiếp là tìm bản vẽ kế
      searchBox.current!.select()
    }
  }

  function handleListKey(event: KeyboardEvent) {
    if ((event.target as Element).matches('select')) return
    const row = (event.target as Element).closest('li')
    if (event.key.toLowerCase() === 'r' && !event.ctrlKey && !event.metaKey) {
      row?.querySelector<HTMLInputElement>('input.revise')?.click()
      return
    }
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key]
    if (!step) return
    event.preventDefault()
    const items = rows()
    // Phím mũi tên trên nút "Revised" đi tiếp từ dòng của nó
    const box = row?.querySelector<HTMLInputElement>('input[data-row]')
    const position = box ? items.indexOf(box) : -1
    const next = items[position + step]
    if (next) next.focus()
    else if (step < 0) searchBox.current!.focus()
  }

  const chip = (value: string | undefined, label: string, count: number) => (
    <button
      type="button"
      key={label}
      className="chip"
      aria-pressed={showSelected ? value === 'selected' : value === block}
      onClick={() => setFilter(value)}
    >
      {label}
      <em>{count}</em>
    </button>
  )

  return (
    <fieldset className="picker" disabled={disabled}>
      <legend className="sr-only">Select drawings</legend>
      <div className="picker-toolbar">
        <SearchInput
          ref={searchBox}
          value={search}
          label="Search drawings"
          placeholder="Search by code or name, e.g. 0070 or Sohle…"
          onChange={setSearch}
          onKeyDown={handleSearchKey}
        />
        <div className="chips" role="group" aria-label="Filter by block">
          {chip(undefined, 'All', drawings.length)}
          {blocks.length > 1 &&
            blocks.map(([section, items]) => chip(section, section, items.length))}
          {selected.size > 0 && chip('selected', 'Selected', selected.size)}
        </div>
        <div className="picker-status">
          {teamRows.length > 1 && (
            <span className="team-shortcuts">
              Choose a team, then <kbd>Shift</kbd> + click the last team field for a range or
              {' '}<kbd>Ctrl</kbd> + click individual team fields.
            </span>
          )}
          {(terms.length > 0 || block) && matches.length > 0 && (
            <button type="button" className="ghost small" onClick={() => select(matches, !allChosen)}>
              {allChosen ? 'Clear' : 'Select'} {matches.length} shown
            </button>
          )}
          {revisable.length > 0 && (
            <button type="button" className="small" onClick={() => onRevise(revisable, !allRevised)}>
              {allRevised
                ? `Clear ${revisable.length} index increases`
                : `Increase index for ${revisable.length} selected`}
            </button>
          )}
        </div>
      </div>

      <div ref={list} className="picker-list" onKeyDown={handleListKey}>
        {matches.length === 0 && (
          <p className="picker-empty">No drawings match “{search}”.</p>
        )}
        {[...groups].map(([section, items]) => (
          <DrawingGroup
            assignments={props.assignments}
            teamRows={teamRows}
            key={section}
            section={section}
            drawings={items}
            selected={selected}
            revised={revised}
            nextIndex={nextIndex}
            mark={highlighter(terms)}
            target={terms.length > 0 ? visible[0]?.drawing_id : undefined}
            open={isOpen(section)}
            onToggleOpen={() => toggleOpen(section)}
            onToggle={toggle}
            onRevise={revise}
            onSelectAll={select}
          />
        ))}
      </div>
    </fieldset>
  )
}
