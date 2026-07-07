import type { ThreeCommand } from './types/three-command'

export type ChatEvent =
  | { type: 'token'; text: string }
  | { type: 'command'; commands: ThreeCommand[] }
  | { type: 'done'; conversation_id: string }

export async function streamChat(
  payload: Record<string, unknown>,
  onEvent: (event: ChatEvent) => void,
): Promise<void> {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok || !response.body) {
    throw new Error(await response.text())
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    let boundary = buffer.indexOf('\n\n')
    while (boundary >= 0) {
      const raw = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      const parsed = parseSse(raw)
      if (parsed) onEvent(parsed)
      boundary = buffer.indexOf('\n\n')
    }
  }
}

function parseSse(raw: string): ChatEvent | null {
  const eventLine = raw.split('\n').find((line) => line.startsWith('event:'))
  const dataLine = raw.split('\n').find((line) => line.startsWith('data:'))
  if (!eventLine || !dataLine) return null

  const event = eventLine.replace('event:', '').trim()
  const data = JSON.parse(dataLine.replace('data:', '').trim())
  if (event === 'token') return { type: 'token', text: data.text ?? '' }
  if (event === 'command') return { type: 'command', commands: data.commands ?? [] }
  if (event === 'done') return { type: 'done', conversation_id: data.conversation_id ?? '' }
  return null
}
