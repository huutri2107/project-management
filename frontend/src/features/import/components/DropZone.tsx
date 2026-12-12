import { useEffect, useState, type DragEvent } from 'react'

import { Icon } from '../../../shared/components/Icon'

const EXTENSIONS = ['.xlsm', '.xlsx']

interface Props {
  onFile: (file: File) => void
  onReject: (message: string) => void
}

/** Vùng kéo thả hoặc bấm để chọn file Planliste. Ô file thật nằm ẩn nhưng vẫn focus được. */
export function DropZone({ onFile, onReject }: Props) {
  const [dragging, setDragging] = useState(false)

  // Thả trượt ra ngoài vùng thì trình duyệt sẽ mở file và rời khỏi app
  useEffect(() => {
    const block = (event: Event) => event.preventDefault()
    window.addEventListener('dragover', block)
    window.addEventListener('drop', block)
    return () => {
      window.removeEventListener('dragover', block)
      window.removeEventListener('drop', block)
    }
  }, [])

  function take(files: FileList | null) {
    const file = files?.[0]
    if (!file) return
    if (files.length > 1) onReject('Only one file can be added at a time.')
    else if (!EXTENSIONS.some((extension) => file.name.toLowerCase().endsWith(extension)))
      onReject(`“${file.name}” is not an .xlsm or .xlsx Excel file.`)
    else onFile(file)
  }

  function handleDrop(event: DragEvent) {
    event.preventDefault()
    setDragging(false)
    take(event.dataTransfer.files)
  }

  return (
    <label
      className={dragging ? 'drop-zone dragging' : 'drop-zone'}
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={(event) => {
        // Đi qua phần tử con cũng phát dragleave
        if (!event.currentTarget.contains(event.relatedTarget as Node)) setDragging(false)
      }}
      onDrop={handleDrop}
    >
      <Icon name="upload" />
      <strong>{dragging ? 'Drop the file here' : 'Drag and drop the Planliste file here'}</strong>
      <span className="btn primary">Choose file</span>
      <small>Excel .xlsm or .xlsx, up to 25 MB</small>
      <input
        className="sr-only"
        type="file"
        accept={EXTENSIONS.join(',')}
        onChange={(event) => {
          take(event.target.files)
          // Chọn lại đúng file đó (sau khi sửa) vẫn phải chạy
          event.target.value = ''
        }}
      />
    </label>
  )
}
