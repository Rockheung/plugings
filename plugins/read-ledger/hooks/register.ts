import type { Register } from 'claude-code'

type Doc = { path: string; mentions: string }
type Span = [number, number]
type Seen = { total: number; spans: Span[] }

const ledger = new Map<string, Seen>()
let docs: Doc[] = []

const isRegistered = (filePath: string) =>
  docs.some(doc => filePath.endsWith('/' + doc.path))

function addSpan(seen: Seen, span: Span): Seen {
  const sorted = [...seen.spans, span].sort((a, b) => a[0] - b[0])
  const spans: Span[] = []
  for (const [start, end] of sorted) {
    const last = spans[spans.length - 1]
    if (last !== undefined && start <= last[1] + 1) last[1] = Math.max(last[1], end)
    else spans.push([start, end])
  }
  return { total: seen.total, spans }
}

function gapsOf({ total, spans }: Seen): Span[] {
  const gaps: Span[] = []
  let expected = 1
  for (const [start, end] of spans) {
    if (start > expected) gaps.push([expected, start - 1])
    expected = Math.max(expected, end + 1)
  }
  if (expected <= total) gaps.push([expected, total])
  return gaps
}

const lineCount = (gaps: Span[]) =>
  gaps.reduce((sum, [start, end]) => sum + end - start + 1, 0)

function reasonFor(text: string): string | undefined {
  const reasons: string[] = []
  for (const doc of docs) {
    if (!new RegExp(doc.mentions).test(text)) continue
    const copies = [...ledger]
      .filter(([filePath]) => filePath.endsWith('/' + doc.path))
      .map(([, seen]) => gapsOf(seen))
      .sort((a, b) => lineCount(a) - lineCount(b))
    const best = copies[0]
    if (best !== undefined && best.length === 0) continue
    reasons.push(
      best === undefined
        ? `${doc.path}: 읽은 기록이 없다.`
        : `${doc.path}: 읽지 않은 구간 ${best.map(([start, end]) => `${start}-${end}`).join(', ')}줄.`,
    )
  }
  if (reasons.length === 0) return undefined
  return `${reasons.join(' ')} Read 도구로 읽은 뒤에 근거로 써라(Bash 의 sed·grep·head 로 읽은 것은 기록되지 않는다). 읽을 수 없으면 읽지 못한 사유를 적어라.`
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const home = await $.env.get('HOME')
    try {
      const parsed = JSON.parse(await $.fs.read(`${home}/.claude/normative-docs.json`))
      docs = Array.isArray(parsed) ? parsed : []
    } catch {
      docs = []
    }
    return next(e)
  })

  on('tool.call', { tool: 'Read' }, async ($, e, next) => {
    const ran = await next(e)
    if (
      e.agentId === undefined &&
      ran.deny === undefined &&
      ran.isError !== true &&
      ran.result?.type === 'text' &&
      isRegistered(ran.result.file.filePath)
    ) {
      const { filePath, startLine, numLines, totalLines } = ran.result.file
      const before = ledger.get(filePath)
      const seen = before?.total === totalLines ? before : { total: totalLines, spans: [] }
      ledger.set(
        filePath,
        numLines > 0 ? addSpan(seen, [startLine, startLine + numLines - 1]) : seen,
      )
    }
    return ran
  })

  on('tool.call', { tool: ['Agent', 'Write', 'Bash'] }, async ($, e, next) => {
    const text = e.tool === 'Agent' ? e.prompt : e.tool === 'Write' ? e.content : e.command
    const reason = e.agentId === undefined ? reasonFor(text) : undefined
    return reason === undefined ? next(e) : { deny: reason }
  })

  on('classic.Stop', async ($, e, next) => {
    const reason = e.stop_hook_active ? undefined : reasonFor(e.last_assistant_message ?? '')
    return reason === undefined ? next(e) : { block: reason }
  })

  on('session.compact', async ($, e, next) => {
    const done = await next(e)
    if (done.skip === undefined && e.agentId === undefined && e.trigger !== 'precompute') ledger.clear()
    return done
  })

  on('session.end', { reason: 'clear' }, async ($, e, next) => {
    ledger.clear()
    return next(e)
  })
}
