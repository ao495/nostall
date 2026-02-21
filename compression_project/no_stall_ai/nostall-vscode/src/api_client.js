/**
 * NoStall API Client
 *
 * Handles communication with NoStall API and local Ollama fallback.
 */

const fetchImpl = (() => {
    if (typeof fetch === 'function') {
        return fetch.bind(globalThis);
    }
    try {
        return require('node-fetch');
    } catch {
        return null;
    }
})();

const DEFAULT_MODEL = 'qwen2.5-coder:1.5b-instruct';
const DEFAULT_MODE = 'auto';

class NoStallAPIClient {
    constructor(baseUrl = 'http://127.0.0.1:8000', options = {}) {
        this.baseUrl = baseUrl;
        this.ollamaBaseUrl = options.ollamaBaseUrl || 'http://127.0.0.1:11434';
        this.timeoutMs = options.timeoutMs || 45000;
        this.healthTtlMs = options.healthTtlMs || 15000;
        this.maxRetries = options.maxRetries || 3;
        this.handshakeCache = {
            ts: 0,
            nostallHealthy: false,
            ollamaHealthy: false,
        };
    }

    async query(input, options = {}) {
        const {
            model = DEFAULT_MODEL,
            mode = DEFAULT_MODE,
            timeout_seconds = 30,
            allow_local_fallback = true,
        } = options;

        if (!fetchImpl) {
            return this._errorResult('Fetch implementation not available', model, mode);
        }

        const startedAt = Date.now();
        const payload = { input, model, mode, timeout_seconds };

        const preferredPath = await this._resolvePreferredPath();
        if (preferredPath === 'ollama') {
            const fallbackResult = await this._queryOllama(payload);
            if (fallbackResult.status === 'completed') {
                return fallbackResult;
            }
        }

        const primaryResult = await this._queryNoStallWithRetry(payload);
        if (primaryResult.status === 'completed') {
            return primaryResult;
        }

        if (allow_local_fallback) {
            const fallbackResult = await this._queryOllama(payload);
            if (fallbackResult.status === 'completed') {
                return fallbackResult;
            }
        }

        return {
            output: '',
            status: 'error',
            model,
            error: primaryResult.error || `NoStall request failed after ${Date.now() - startedAt}ms`,
            meta: {
                mode,
                latency_ms: Date.now() - startedAt,
                source: 'nostall',
                attempt: this.maxRetries,
            },
        };
    }

    async health() {
        const status = await this._refreshHealth();
        return Boolean(status.nostallHealthy || status.ollamaHealthy);
    }

    async healthStatus() {
        const status = await this._refreshHealth();
        if (status.nostallHealthy && status.ollamaHealthy) {
            return {
                state: 'healthy',
                label: 'Healthy (NoStall + Ollama)',
                nostallHealthy: true,
                ollamaHealthy: true,
            };
        }
        if (status.nostallHealthy && !status.ollamaHealthy) {
            return {
                state: 'degraded',
                label: 'Degraded (NoStall only)',
                nostallHealthy: true,
                ollamaHealthy: false,
            };
        }
        if (!status.nostallHealthy && status.ollamaHealthy) {
            return {
                state: 'fallback',
                label: 'Fallback (Ollama only)',
                nostallHealthy: false,
                ollamaHealthy: true,
            };
        }
        return {
            state: 'unhealthy',
            label: 'Unhealthy (No backend)',
            nostallHealthy: false,
            ollamaHealthy: false,
        };
    }

    async batchQuery(input, models = [], mode = DEFAULT_MODE) {
        const targetModels = models.length > 0 ? models : [
            'qwen2.5-coder:1.5b-instruct',
            'llama3.2:1b-instruct',
            'deepseek-coder:1.3b-instruct',
        ];

        const results = await Promise.all(
            targetModels.map((model) => this.query(input, { model, mode }))
        );
        return { results, status: 'completed' };
    }

    async _queryNoStallWithRetry(payload) {
        let lastError = '';
        for (let attempt = 1; attempt <= this.maxRetries; attempt += 1) {
            const startedAt = Date.now();
            try {
                const response = await this._fetchJson(`${this.baseUrl}/v1/nostall/query`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload),
                }, this.timeoutMs);

                if (!response.ok) {
                    lastError = `HTTP ${response.status}: ${response.statusText}`;
                } else {
                    const data = await response.json();
                    return this._normalizeNoStallResponse(data, payload, Date.now() - startedAt, attempt);
                }
            } catch (error) {
                lastError = error.message || String(error);
            }

            if (attempt < this.maxRetries) {
                await this._sleep(200 * Math.pow(2, attempt - 1));
            }
        }
        return this._errorResult(lastError || 'NoStall request failed', payload.model, payload.mode);
    }

    async _queryOllama(payload) {
        const startedAt = Date.now();
        try {
            const response = await this._fetchJson(`${this.ollamaBaseUrl}/api/generate`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    model: payload.model,
                    prompt: payload.input,
                    stream: false,
                }),
            }, this.timeoutMs);

            if (!response.ok) {
                return this._errorResult(`Ollama HTTP ${response.status}`, payload.model, payload.mode);
            }

            const data = await response.json();
            const output = data.response || '';
            return {
                output,
                status: output ? 'completed' : 'error',
                model: payload.model,
                error: output ? null : 'Empty response from Ollama',
                meta: {
                    mode: payload.mode,
                    latency_ms: Date.now() - startedAt,
                    drift: 0,
                    cached: false,
                    attempt: 1,
                    source: 'ollama_fallback',
                },
            };
        } catch (error) {
            return this._errorResult(`Ollama fallback failed: ${error.message || error}`, payload.model, payload.mode);
        }
    }

    _normalizeNoStallResponse(data, payload, latencyMs, attempt) {
        const meta = data.meta || {};
        return {
            output: data.output || '',
            status: data.status || (data.error ? 'error' : 'completed'),
            model: data.model || payload.model,
            error: data.error || null,
            meta: {
                mode: meta.mode || payload.mode,
                latency_ms: meta.latency_ms || latencyMs,
                drift: meta.drift,
                cached: Boolean(meta.cached),
                attempt: meta.attempt || attempt,
                source: 'nostall',
            },
        };
    }

    _errorResult(message, model, mode) {
        return {
            output: '',
            status: 'error',
            model: model || DEFAULT_MODEL,
            error: message,
            meta: {
                mode: mode || DEFAULT_MODE,
                source: 'nostall',
            },
        };
    }

    async _resolvePreferredPath() {
        const status = await this._refreshHealth();
        if (!status.nostallHealthy && status.ollamaHealthy) {
            return 'ollama';
        }
        return 'nostall';
    }

    async _refreshHealth() {
        const now = Date.now();
        if (now - this.handshakeCache.ts < this.healthTtlMs) {
            return this.handshakeCache;
        }

        const [nostallHealthy, ollamaHealthy] = await Promise.all([
            this._checkNoStallHealth(),
            this._checkOllamaHealth(),
        ]);

        this.handshakeCache = {
            ts: now,
            nostallHealthy,
            ollamaHealthy,
        };
        return this.handshakeCache;
    }

    async _checkNoStallHealth() {
        try {
            const response = await this._fetchJson(`${this.baseUrl}/api/health`, {}, 4000);
            return response.ok;
        } catch {
            return false;
        }
    }

    async _checkOllamaHealth() {
        try {
            const response = await this._fetchJson(`${this.ollamaBaseUrl}/api/tags`, {}, 3000);
            return response.ok;
        } catch {
            return false;
        }
    }

    async _fetchJson(url, options = {}, timeoutMs = 10000) {
        const controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
        const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
        try {
            const requestOptions = { ...options };
            if (controller) {
                requestOptions.signal = controller.signal;
            } else {
                requestOptions.timeout = timeoutMs;
            }
            return await fetchImpl(url, requestOptions);
        } finally {
            if (timer) {
                clearTimeout(timer);
            }
        }
    }

    async _sleep(ms) {
        return new Promise((resolve) => setTimeout(resolve, ms));
    }
}

module.exports = NoStallAPIClient;
