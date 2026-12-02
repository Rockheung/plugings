import { expect, test } from 'claude-code/testing'
import type { SessionMessage } from 'claude-code'
import type { TestBody } from 'claude-code/testing'

const DOC = '/repo/src/lab/PRINCIPLES.md'
const REGISTRY = JSON.stringify([
  { path: 'src/lab/PRINCIPLES.md', mentions: '원칙\\s*\\d+|PRINCIPLES\\.md' },
])
const START = { surface: 'terminal', isInteractive: true, cwd: '/work' } as const
const BRIEF = { tool: 'Agent', description: 'label', prompt: '원칙 10 으로 번호를 매겨라' } as const

type On = Parameters<TestBody>[1]

const SUMMARY: SessionMessage[] = [{ role: 'user', text: 'summary', toolUses: [] }]

function stub(on: On) {
  const read = { startLine: 1, numLines: 100, totalLines: 100 }
  on('env.get', () => ({ value: '/home' }))
  on('fs.read', () => ({ value: REGISTRY }))
  on('session.start', () => ({ cwd: '/work' }))
  on('session.compact', () => ({ messages: SUMMARY }))
  on('classic.Stop', () => ({}))
  on('tool.call', (_$, e) =>
    e.tool === 'Read'
      ? { result: { type: 'text', file: { filePath: DOC, content: '', ...read } } }
      : { result: 'ok' },
  )
  return read
}

test('an Agent prompt that cites an unread document is refused', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const ran = await $.tool.call(BRIEF)
  expect(ran.deny ?? ran.text).toMatch(/PRINCIPLES\.md: 읽은 기록이 없다/)
})

test('a partial Read still refuses and names the unread lines', async ($, on) => {
  const read = stub(on)
  read.numLines = 40
  await $.session.start(START)
  await $.tool.call({ tool: 'Read', file_path: DOC, limit: 40 })
  const ran = await $.tool.call(BRIEF)
  expect(ran.deny ?? ran.text).toMatch(/읽지 않은 구간 41-100줄/)
})

test('two Reads that together cover the file open the gate', async ($, on) => {
  const read = stub(on)
  await $.session.start(START)
  read.numLines = 40
  await $.tool.call({ tool: 'Read', file_path: DOC, limit: 40 })
  read.startLine = 41
  read.numLines = 60
  await $.tool.call({ tool: 'Read', file_path: DOC, offset: 41 })
  const ran = await $.tool.call(BRIEF)
  expect(ran.deny ?? ran.text).not.toMatch(/PRINCIPLES/)
})

test('a subagent Read does not open the gate for the main loop', async ($, on) => {
  stub(on)
  await $.session.start(START)
  await $.tool.call({ tool: 'Read', file_path: DOC, agentId: 'sub-1' })
  const ran = await $.tool.call(BRIEF)
  expect(ran.deny ?? ran.text).toMatch(/읽은 기록이 없다/)
})

test('a compaction clears the ledger', async ($, on) => {
  stub(on)
  await $.session.start(START)
  await $.tool.call({ tool: 'Read', file_path: DOC })
  const open = await $.tool.call(BRIEF)
  expect(open.deny ?? open.text).not.toMatch(/PRINCIPLES/)
  await $.session.compact({ trigger: 'manual', messages: SUMMARY })
  const closed = await $.tool.call(BRIEF)
  expect(closed.deny ?? closed.text).toMatch(/읽은 기록이 없다/)
})

test('a final answer that cites an unread document is blocked once', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const first = await $.classic.Stop({ stop_hook_active: false, last_assistant_message: '원칙 10 은 노출 범위 이야기다' })
  expect(first.block).toMatch(/PRINCIPLES\.md: 읽은 기록이 없다/)
  const second = await $.classic.Stop({ stop_hook_active: true, last_assistant_message: '원칙 10 은 노출 범위 이야기다' })
  expect(second.block).toBeUndefined()
})

test('an answer that cites no registered document passes', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const ran = await $.classic.Stop({ stop_hook_active: false, last_assistant_message: '끝났다' })
  expect(ran.block).toBeUndefined()
})

test('a Bash heredoc brief that cites an unread document is refused', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const command = "cat > TASK.md <<EOF\n기준 문서: src/lab/PRINCIPLES.md\n- 노출 범위 이야기 → 10\nEOF"
  const ran = await $.tool.call({ tool: 'Bash', command })
  expect(ran.deny ?? ran.text).toMatch(/PRINCIPLES\.md: 읽은 기록이 없다/)
})

test('a Write of a brief that cites an unread document is refused', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const ran = await $.tool.call({ tool: 'Write', file_path: '/work/brief.md', content: '원칙 10 으로 번호를 매겨라' })
  expect(ran.deny ?? ran.text).toMatch(/읽은 기록이 없다/)
})

test('Bash and Write that cite nothing registered pass', async ($, on) => {
  stub(on)
  await $.session.start(START)
  const bash = await $.tool.call({ tool: 'Bash', command: 'ls -la' })
  const write = await $.tool.call({ tool: 'Write', file_path: '/work/a.md', content: 'hello' })
  expect(bash.deny ?? bash.text).not.toMatch(/읽은 기록/)
  expect(write.deny ?? write.text).not.toMatch(/읽은 기록/)
})
