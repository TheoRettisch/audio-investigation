// Evaluate only this installed file in functions.exec. The runtime has no Node or Web Crypto.
(async function present(request, {execute, show, emit, identified = false}) {
  // SHA-256 of the ASCII base64 transport. Python binds this digest to the verified WAV.
  function digest(data) {
    const h = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
               0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]
    const k = [
      0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
      0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
      0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
      0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
      0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
      0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
      0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
      0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2,
    ]
    const bytes = new Uint8Array(Math.ceil((data.length + 9) / 64) * 64)
    const view = new DataView(bytes.buffer)
    for (let i = 0; i < data.length; i++) bytes[i] = data.charCodeAt(i)
    bytes[data.length] = 128
    view.setUint32(bytes.length - 4, data.length * 8)
    const r = (x, n) => (x >>> n) | (x << (32 - n))
    const w = new Int32Array(64)
    for (let pos = 0; pos < bytes.length; pos += 64) {
      for (let i = 0; i < 16; i++) w[i] = view.getInt32(pos + i * 4)
      for (let i = 16; i < 64; i++) {
        const x = w[i-15], y = w[i-2]
        w[i] = w[i-16] + (r(x,7)^r(x,18)^(x>>>3)) + w[i-7] + (r(y,17)^r(y,19)^(y>>>10))
      }
      let [a,b,c,d,e,f,g,t] = h
      for (let i = 0; i < 64; i++) {
        const p = t + (r(e,6)^r(e,11)^r(e,25)) + ((e&f)^(~e&g)) + k[i] + w[i]
        const q = (r(a,2)^r(a,13)^r(a,22)) + ((a&b)^(a&c)^(b&c))
        ;[a,b,c,d,e,f,g,t] = [(p+q)|0,a,b,c,(d+p)|0,e,f,g]
      }
      ;[a,b,c,d,e,f,g,t].forEach((value,i) => { h[i] = (h[i]+value) >>> 0 })
    }
    return h.map(n => n.toString(16).padStart(8, "0")).join("")
  }

  const check = valid => { if (!valid) throw Error("Incomplete or invalid listening transfer") }
  const {handle, ledger, items, verified_isolated = false, finish = false} = request
  check(typeof emit === "function" && typeof show === "function")
  check(Array.isArray(items) && items.length && items.length <= 10)
  const wanted = identified ? items : items.slice(0, 1)
  const uuid = value => typeof value === "string" && /^[0-9a-f]{32}$/.test(value)
  check([handle, ledger, ...wanted].every(uuid) && new Set(wanted).size === wanted.length)

  async function call(action, fields) {
    const body = JSON.stringify({handle, ledger, verified_isolated, ...fields})
    const cmd = "~/.venvs/audio-investigation/bin/python -IB " +
      "~/.codex/skills/audio-investigation/scripts/listen.py " + action + " '" +
      body.replaceAll("'", "'\\''") + "'"
    const result = await execute({cmd, max_output_tokens: 30000, yield_time_ms: 30000})
    if (result.exit_code !== 0 || result.session_id != null)
      throw Error("Listening " + action + " unconfirmed. Stop and reconcile.")
    try { return JSON.parse(result.output) }
    catch { throw Error("Invalid listening " + action + " result") }
  }

  const tickets = await call("reserve", {items: wanted, finish})
  if (tickets?.audio_too_large === true)
    throw Error("audio_too_large. Stop here. Continue in a fresh conversation.")
  if (tickets?.outside_unknown === true)
    throw Error("Outside audio unknown. Stop and reconcile before listening.")
  if (tickets?.deferred === true)
    throw Error("Listening deferred by budget or transfer limit. Resume to check for fitting items.")
  check(Array.isArray(tickets) && tickets.length === wanted.length)
  const pairs = tickets.map(({item, attempt}, i) => {
    check(item === wanted[i] && uuid(attempt))
    return {item, attempt}
  })
  check(new Set(pairs.map(p => p.attempt)).size === wanted.length)
  const payloads = []
  try {
    for (const [i, pair] of pairs.entries()) {
      const {length, chunk, digest: expected} = tickets[i]
      check(Number.isInteger(length) && length > 0 && length <= 1048576 && chunk === 24576)
      let data = ""
      for (let offset = 0; offset < length; offset += chunk) {
        const part = await call("chunk", {...pair, offset})
        check(part.item === pair.item && part.attempt === pair.attempt && part.offset === offset)
        check(typeof part.data === "string" && part.data.length === Math.min(chunk, length - offset))
        check(/^[A-Za-z0-9+/]+=*$/.test(part.data))
        data += part.data
      }
      check(data.length === length && digest(data) === expected)
      payloads.push(data)
    }
  } catch (error) {
    await call("reject", {pairs})
    throw error
  }
  for (const [i, pair] of pairs.entries()) {
    // Once marker persistence is uncertain, recovery owns the charge.
    const marker = await call("dispatch", pair)
    if (marker?.deferred === true) {
      if (i + 1 < pairs.length) await call("reject", {pairs: pairs.slice(i + 1)})
      throw Error("Listening dispatch deferred. Check the conversation balance before continuing.")
    }
    check(marker?.dispatched === true && marker.item === pair.item && marker.attempt === pair.attempt)
    show(pair)
    try {
      await emit("data:audio/wav;base64," + payloads[i])
    } catch (error) {
      const oversized = error?.code === "audio_too_large" || error?.error?.code === "audio_too_large"
        || /\baudio_too_large\b/.test(String(error?.message ?? error))
      if (oversized) await call("audio_too_large", {})
      await call("observe", {...pair, evidence: "uncertain"})
      if (i + 1 < pairs.length) await call("reject", {pairs: pairs.slice(i + 1)})
      if (oversized)
        throw Error("audio_too_large. Stop here. Continue with fewer or shorter clips in a fresh conversation.")
      throw Error("Native call uncertain. No receipt confirmed.")
    }
  }
})
