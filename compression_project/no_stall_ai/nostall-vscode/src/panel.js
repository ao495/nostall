/**
 * NoStall Webview Panel
 * 
 * Creates and manages the NoStall UI panel in VSCode.
 */

const vscode = require('vscode');
const path = require('path');
const NoStallAPIClient = require('./api_client');

let globalPanel = null;

/**
 * Create NoStall panel
 * 
 * @param {vscode.Uri} extensionUri - Extension URI
 * @returns {vscode.WebviewPanel}
 */
function createPanel(extensionUri) {
    // Show existing panel if available
    if (globalPanel) {
        globalPanel.reveal(vscode.ViewColumn.Beside);
        return globalPanel;
    }

    // Create new panel
    globalPanel = vscode.window.createWebviewPanel(
        'nostall',
        'NoStall AI',
        vscode.ViewColumn.Beside,
        {
            enableScripts: true,
            retainContextWhenHidden: true,
            localResourceRoots: [
                vscode.Uri.joinPath(extensionUri, 'media'),
            ],
        }
    );

    // Set HTML content
    const htmlPath = vscode.Uri.joinPath(extensionUri, 'media', 'ui.html');
    const stylePath = vscode.Uri.joinPath(extensionUri, 'media', 'style.css');
    const scriptPath = vscode.Uri.joinPath(extensionUri, 'media', 'app.js');

    const htmlUri = globalPanel.webview.asWebviewUri(htmlPath);
    const styleUri = globalPanel.webview.asWebviewUri(stylePath);
    const scriptUri = globalPanel.webview.asWebviewUri(scriptPath);

    globalPanel.webview.html = getWebviewContent(styleUri, scriptUri);

    // Initialize API client
    const apiClient = new NoStallAPIClient();

    // Message handler
    globalPanel.webview.onDidReceiveMessage(async (message) => {
        console.log('[NoStall Panel] Message:', message.command);

        switch (message.command) {
            case 'run':
                await handleRun(globalPanel, apiClient, message);
                break;

            case 'health-check':
                await handleHealthCheck(globalPanel, apiClient);
                break;

            case 'batch-run':
                await handleBatchRun(globalPanel, apiClient, message);
                break;

            default:
                console.log('[NoStall Panel] Unknown command');
        }
    });

    // Cleanup on panel close
    globalPanel.onDidDispose(() => {
        globalPanel = null;
    });

    return globalPanel;
}

/**
 * Handle run command
 */
async function handleRun(panel, apiClient, message) {
    const { input, model, mode } = message;

    // Send busy state
    panel.webview.postMessage({
        command: 'running',
        status: true,
    });

    // Call API
    const result = await apiClient.query(input, { model, mode });

    // Send result
    panel.webview.postMessage({
        command: 'result',
        data: result,
    });

    panel.webview.postMessage({
        command: 'running',
        status: false,
    });
}

/**
 * Handle health check
 */
async function handleHealthCheck(panel, apiClient) {
    const health = await apiClient.healthStatus();
    const isHealthy = health.state !== 'unhealthy';

    panel.webview.postMessage({
        command: 'health-check-result',
        healthy: isHealthy,
        health,
    });

    if (!isHealthy) {
        vscode.window.showWarningMessage(
            'NoStall API is not responding. Make sure the server is running.'
        );
    }
}

/**
 * Handle batch run (parallel inference)
 */
async function handleBatchRun(panel, apiClient, message) {
    const { input, models, mode } = message;

    panel.webview.postMessage({
        command: 'running',
        status: true,
    });

    const result = await apiClient.batchQuery(input, models, mode);

    panel.webview.postMessage({
        command: 'batch-result',
        data: result,
    });

    panel.webview.postMessage({
        command: 'running',
        status: false,
    });
}

/**
 * Generate webview HTML
 */
function getWebviewContent(styleUri, scriptUri) {
    return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NoStall AI</title>
    <link rel="stylesheet" href="${styleUri}">
</head>
<body>
    <div class="container">
        <header>
            <h1>🚀 NoStall AI</h1>
            <p>Stable Local LLM Inference</p>
        </header>

        <div class="status-bar">
            <button id="health-btn" class="btn-health">⊙ Check Health</button>
            <span id="status-indicator" class="status unknown">Checking...</span>
        </div>

        <div class="controls">
            <div class="control-group">
                <label for="mode-select">Mode:</label>
                <select id="mode-select">
                    <option value="auto">Auto</option>
                    <option value="code">Code</option>
                    <option value="analyze">Analyze</option>
                    <option value="write">Write</option>
                </select>
            </div>

            <div class="control-group">
                <label for="model-select">Model:</label>
                <select id="model-select">
                    <option value="qwen2.5-coder:1.5b-instruct">Qwen 1.5B (Code)</option>
                    <option value="llama3.2:1b-instruct">Llama 3.2 (Stable)</option>
                    <option value="deepseek-coder:1.3b-instruct">DeepSeek 1.3B (Analyze)</option>
                </select>
            </div>
        </div>

        <div class="input-section">
            <label for="prompt-input">Prompt:</label>
            <textarea 
                id="prompt-input" 
                placeholder="Enter your prompt here..." 
                rows="6"
            ></textarea>
        </div>

        <div class="action-buttons">
            <button id="run-btn" class="btn-primary">▶ Run</button>
            <button id="parallel-btn" class="btn-secondary">⚡ Parallel</button>
        </div>

        <div class="output-section" id="output-section" style="display: none;">
            <h3>Result</h3>
            <div id="result-indicator" class="result-meta"></div>
            <pre id="result-output" class="result-text"></pre>
        </div>

        <div class="parallel-section" id="parallel-section" style="display: none;">
            <h3>Parallel Results</h3>
            <div id="parallel-results" class="parallel-grid"></div>
        </div>

        <footer>
            <p>NoStall × VSCode × Local LLM</p>
        </footer>
    </div>

    <script src="${scriptUri}"></script>
</body>
</html>`;
}

module.exports = {
    createPanel,
};
