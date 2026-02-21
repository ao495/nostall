/**
 * NoStall UI Controller
 * 
 * Handles all client-side logic for the NoStall panel.
 */

(function () {
    const vscode = acquireVsCodeApi();

    // State
    let isRunning = false;
    let lastResult = null;

    // DOM Elements
    const modeSelect = document.getElementById('mode-select');
    const modelSelect = document.getElementById('model-select');
    const promptInput = document.getElementById('prompt-input');
    const runBtn = document.getElementById('run-btn');
    const parallelBtn = document.getElementById('parallel-btn');
    const healthBtn = document.getElementById('health-btn');
    const statusIndicator = document.getElementById('status-indicator');
    const outputSection = document.getElementById('output-section');
    const resultIndicator = document.getElementById('result-indicator');
    const resultOutput = document.getElementById('result-output');
    const parallelSection = document.getElementById('parallel-section');
    const parallelResults = document.getElementById('parallel-results');

    // Initialize
    function init() {
        console.log('[NoStall UI] Initializing...');

        runBtn.addEventListener('click', handleRun);
        parallelBtn.addEventListener('click', handleParallelRun);
        healthBtn.addEventListener('click', handleHealthCheck);

        // Auto-focus on prompt
        promptInput.focus();

        // Check health on load
        setTimeout(handleHealthCheck, 500);
        setInterval(handleHealthCheck, 20000);
    }

    /**
     * Handle Run button
     */
    async function handleRun() {
        const prompt = promptInput.value.trim();
        if (!prompt) {
            alert('Please enter a prompt');
            return;
        }

        const mode = modeSelect.value;
        const model = modelSelect.value;

        setRunning(true);
        outputSection.style.display = 'none';
        parallelSection.style.display = 'none';

        console.log(`[NoStall UI] Running with mode=${mode}, model=${model}`);

        vscode.postMessage({
            command: 'run',
            input: prompt,
            mode,
            model,
        });
    }

    /**
     * Handle Parallel Run button
     */
    async function handleParallelRun() {
        const prompt = promptInput.value.trim();
        if (!prompt) {
            alert('Please enter a prompt');
            return;
        }

        const mode = modeSelect.value;

        setRunning(true);
        outputSection.style.display = 'none';
        parallelSection.style.display = 'block';
        parallelResults.innerHTML = '<p>Running parallel inference...</p>';

        console.log(`[NoStall UI] Running parallel with mode=${mode}`);

        vscode.postMessage({
            command: 'batch-run',
            input: prompt,
            models: [
                'qwen2.5-coder:1.5b-instruct',
                'llama3.2:1b-instruct',
                'deepseek-coder:1.3b-instruct',
            ],
            mode,
        });
    }

    /**
     * Handle Health Check
     */
    async function handleHealthCheck() {
        console.log('[NoStall UI] Checking health...');

        statusIndicator.className = 'status-indicator status unknown';
        statusIndicator.textContent = 'Checking...';

        vscode.postMessage({
            command: 'health-check',
        });
    }

    /**
     * Set running state
     */
    function setRunning(running) {
        isRunning = running;
        runBtn.disabled = running;
        parallelBtn.disabled = running;

        if (running) {
            runBtn.textContent = '⏳ Running...';
            parallelBtn.textContent = '⏳ Running...';
            runBtn.classList.add('loading');
        } else {
            runBtn.textContent = '▶ Run';
            parallelBtn.textContent = '⚡ Parallel';
            runBtn.classList.remove('loading');
        }
    }

    /**
     * Handle incoming messages from extension
     */
    window.addEventListener('message', (event) => {
        const message = event.data;
        console.log('[NoStall UI] Message:', message.command);

        switch (message.command) {
            case 'result':
                handleResult(message.data);
                break;

            case 'batch-result':
                handleBatchResult(message.data);
                break;

            case 'running':
                setRunning(message.status);
                break;

            case 'health-check-result':
                handleHealthCheckResult(message.health, message.healthy);
                break;

            case 'set-prompt':
                promptInput.value = message.text;
                promptInput.focus();
                break;

            default:
                console.log('[NoStall UI] Unknown message');
        }
    });

    /**
     * Handle result from single run
     */
    function handleResult(data) {
        lastResult = data;
        outputSection.style.display = 'block';
        parallelSection.style.display = 'none';

        // Create metadata display
        const metaHtml = formatMetadata(data.meta);
        resultIndicator.innerHTML = metaHtml;

        // Display result text
        if (data.error) {
            resultOutput.textContent = `❌ Error: ${data.error}`;
            resultOutput.style.color = '#f48771';
        } else {
            resultOutput.textContent = data.output || '(Empty response)';
            resultOutput.style.color = '#e0e0e0';
        }

        // Scroll to result
        outputSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    /**
     * Handle batch results from parallel run
     */
    function handleBatchResult(data) {
        outputSection.style.display = 'none';
        parallelSection.style.display = 'block';

        if (data.error) {
            parallelResults.innerHTML = `<p style="color: #f48771;">❌ Error: ${data.error}</p>`;
            return;
        }

        const results = data.results || [];
        parallelResults.innerHTML = '';

        results.forEach((result, index) => {
            const card = createParallelCard(result, index + 1);
            parallelResults.appendChild(card);
        });

        // Scroll to results
        parallelSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    /**
     * Create parallel result card
     */
    function createParallelCard(result, index) {
        const card = document.createElement('div');
        card.className = 'parallel-card';

        const status = result.status === 'completed' ? '✅' : '❌';
        const model = result.model || 'Unknown';

        const header = document.createElement('div');
        header.className = 'parallel-card-header';
        header.innerHTML = `
            <span class="parallel-card-title">#${index} ${model}</span>
            <span class="parallel-card-badge">${status} ${result.status}</span>
        `;

        const meta = document.createElement('div');
        meta.className = 'parallel-card-meta';
        meta.innerHTML = `
            <span>
                <strong>Latency</strong>
                ${result.latency_ms ? result.latency_ms.toFixed(0) + 'ms' : 'N/A'}
            </span>
            <span>
                <strong>Drift</strong>
                ${result.drift !== undefined ? result.drift.toFixed(2) : 'N/A'}
            </span>
        `;

        const text = document.createElement('div');
        text.className = 'parallel-card-text';
        text.textContent = result.output || (result.error || '(No output)');

        card.appendChild(header);
        card.appendChild(meta);
        card.appendChild(text);

        return card;
    }

    /**
     * Handle health check result
     */
    function handleHealthCheckResult(health, healthy) {
        // Backward compatibility with old boolean-only payload.
        if (!health || !health.state) {
            statusIndicator.className = `status-indicator status ${healthy ? 'healthy' : 'unhealthy'}`;
            statusIndicator.textContent = healthy ? '✓ Healthy' : '✗ Unhealthy';
            return;
        }

        statusIndicator.className = `status-indicator status ${health.state}`;
        switch (health.state) {
            case 'healthy':
                statusIndicator.textContent = '✓ HEALTHY';
                break;
            case 'degraded':
                statusIndicator.textContent = '⚠ DEGRADED';
                break;
            case 'fallback':
                statusIndicator.textContent = '⬇ FALLBACK';
                break;
            default:
                statusIndicator.textContent = '✗ UNHEALTHY';
                break;
        }
        statusIndicator.title = health.label || '';
    }

    /**
     * Format metadata for display
     */
    function formatMetadata(meta) {
        if (!meta) return '';

        const items = [
            {
                label: 'Mode',
                value: meta.mode || 'N/A',
            },
            {
                label: 'Latency',
                value: meta.latency_ms ? meta.latency_ms.toFixed(0) + 'ms' : 'N/A',
            },
            {
                label: 'Drift',
                value: meta.drift !== undefined ? meta.drift.toFixed(2) : 'N/A',
            },
            {
                label: 'Cached',
                value: meta.cached ? '✓ Yes' : 'No',
            },
            {
                label: 'Attempt',
                value: meta.attempt || '1',
            },
        ];

        return items
            .map(
                (item) => `
            <div class="result-meta-item">
                <strong>${item.label}</strong>
                <span>${item.value}</span>
            </div>
        `
            )
            .join('');
    }

    // Start
    init();
})();
