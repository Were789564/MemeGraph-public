// Match scripts/graph_insights.py::suggest. Only the target's situation is
// hidden. The experiment retains every intent and emotion on that meme.
export function predict({ profiles, situations }, target, hide) {
  const { role, known } = profiles[target]
  const support = Object.fromEntries(situations.map(s => [s, []]))
  for (const [id, peer] of Object.entries(profiles)) {
    if (id === target) continue
    const common = role.filter(c => peer.role.includes(c)).length
    if (!common) continue
    const similarity = common / new Set([...role, ...peer.role]).size
    for (const s of peer.known) support[s].push({ id, similarity })
  }
  return situations.filter(s => s === hide || !known.includes(s)).map(id => ({
    id, score: support[id].reduce((n, p) => n + p.similarity, 0),
    peers: support[id].sort((a,b) => b.similarity - a.similarity || b.id.localeCompare(a.id))
  })).sort((a,b) => b.score - a.score || a.id.localeCompare(b.id))
}
