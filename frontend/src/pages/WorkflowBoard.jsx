import { useEffect, useState } from 'react'
import PageHeader from '../components/PageHeader.jsx'

// Drag-and-drop uses the browser's native HTML5 drag API (no extra library).
// Drop on a card to place a task before it; drop on empty column space to put it at the end.
// The whole list is saved to localStorage, so moves AND order survive a reload (first-demo requirement).
const COLUMNS = ['Data Prep', 'Training', 'Evaluation', 'Deployed']
const STORAGE_KEY = 'mlaa.board.v1'
const slug = (s) => s.toLowerCase().replace(/\s+/g, '-')

const seed = [
  { id: 't1', title: 'Clean review dataset', column: 'Data Prep' },
  { id: 't2', title: 'Train v3 (tuned LR)', column: 'Training' },
  { id: 't3', title: 'Compare v2 vs v3 F1', column: 'Evaluation' },
  { id: 't4', title: 'sentiment-clf v2', column: 'Deployed' },
]

function loadTasks() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) ?? seed
  } catch {
    return seed
  }
}

export default function WorkflowBoard() {
  const [tasks, setTasks] = useState(loadTasks)
  const [newTitle, setNewTitle] = useState('')
  const [overColumn, setOverColumn] = useState(null)

  useEffect(() => {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(tasks)) } catch { /* storage unavailable */ }
  }, [tasks])

  // Tasks live in one array; each column shows its tasks in array order.
  // Moving = remove the task, then re-insert it before `beforeId` (or at the end).
  const moveTask = (id, column, beforeId = null) => {
    setTasks((ts) => {
      const task = ts.find((t) => t.id === id)
      if (!task || id === beforeId) return ts
      const rest = ts.filter((t) => t.id !== id)
      const moved = { ...task, column }
      const i = beforeId ? rest.findIndex((t) => t.id === beforeId) : -1
      if (i >= 0) rest.splice(i, 0, moved)
      else rest.push(moved)
      return rest
    })
    setOverColumn(null)
  }

  const addTask = (e) => {
    e.preventDefault()
    if (!newTitle.trim()) return
    setTasks((ts) => [...ts, { id: crypto.randomUUID(), title: newTitle.trim(), column: COLUMNS[0] }])
    setNewTitle('')
  }

  return (
    <>
      <PageHeader title="Workflow Board" subtitle="Drag tasks between stages or reorder them. Changes are saved in this browser.">
        <form onSubmit={addTask} className="flex gap-2">
          <input
            data-testid="new-task-input"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="New task"
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
          <button data-testid="add-task-button" className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm text-white hover:bg-indigo-700">
            Add
          </button>
        </form>
      </PageHeader>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {COLUMNS.map((col) => {
          const colTasks = tasks.filter((t) => t.column === col)
          return (
            <section
              key={col}
              data-testid={`board-column-${slug(col)}`}
              onDragOver={(e) => { e.preventDefault(); setOverColumn(col) }}
              onDragLeave={() => setOverColumn(null)}
              onDrop={(e) => { e.preventDefault(); moveTask(e.dataTransfer.getData('text/plain'), col) }}
              className={`min-h-64 rounded-lg p-3 transition ${overColumn === col ? 'bg-indigo-50 ring-2 ring-indigo-300' : 'bg-slate-100'}`}
            >
              <h3 className="mb-3 text-sm font-semibold text-slate-600">
                {col} <span className="text-slate-400">({colTasks.length})</span>
              </h3>
              <div className="flex flex-col gap-2">
                {colTasks.map((t) => (
                  <article
                    key={t.id}
                    data-testid={`board-card-${t.id}`}
                    draggable
                    onDragStart={(e) => e.dataTransfer.setData('text/plain', t.id)}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault()
                      e.stopPropagation() // handled here, not by the column
                      moveTask(e.dataTransfer.getData('text/plain'), col, t.id)
                    }}
                    className="cursor-grab rounded-md bg-white p-3 text-sm shadow-sm active:cursor-grabbing"
                  >
                    {t.title}
                  </article>
                ))}
              </div>
            </section>
          )
        })}
      </div>
    </>
  )
}
