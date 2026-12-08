/**
 * Minimal Cloudflare Worker Cron keepalive for LingoFlow (Vercel serverless warm-up).
 * Pings /health/ every 5 minutes without cookies, auth tokens, or personal data.
 */
export default {
  async scheduled(_controller, env, _ctx) {
    const target = (env.KEEPALIVE_URL || "https://lingoflow-learn.vercel.app/health/").trim();
    const started = Date.now();
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), 8000);
    try {
      const res = await fetch(target, {
        method: "GET",
        headers: { "user-agent": "LingoFlow-Keepalive/1.0" },
        signal: abort.signal,
      });
      console.log(`keepalive target=${target} status=${res.status} ms=${Date.now() - started}`);
    } catch (err) {
      console.error(`keepalive_failed target=${target} ms=${Date.now() - started} err=${err?.name || "error"}`);
    } finally {
      clearTimeout(timer);
    }
  },
};
