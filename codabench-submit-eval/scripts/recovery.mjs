export class Transient extends Error {}

// Only explicitly classified failures can restart a protected session.
export async function recover(run, pause = ms => new Promise(r => setTimeout(r, ms))) {
  const delays = [2000, 5000, 10000]
  for (let attempt = 0; ; attempt++) {
    try { return await run(attempt) }
    catch (err) {
      if (!(err instanceof Transient) || attempt >= delays.length) throw err
      await pause(delays[attempt])
    }
  }
}
