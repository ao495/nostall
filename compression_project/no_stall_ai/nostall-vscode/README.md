# NoStall VSCode Extension

🚀 **Stable Local LLM Inference in VSCode**

Brings the NoStall OS interface directly into Visual Studio Code. Run stable, driftless AI code generation, analysis, and writing with local models (Qwen, Llama, DeepSeek).

## Features

- ✨ **Single Run**: Execute inference with any model (Qwen, Llama, DeepSeek)
- ⚡ **Parallel Inference**: Run all 3 models simultaneously and compare results
- 🎯 **Mode Selection**: Auto, Code, Analyze, Write modes with optimized temperature/tokens
- 📊 **Real-time Metrics**:
  - Latency monitoring
  - Drift estimation (stability score)
  - Cache hit tracking
  - Attempt counter
- 💾 **Smart Caching**: 1-hour prompt cache for instant retrieval
- 🔄 **Auto-Retry**: Exponential backoff on failure (max 3 attempts)
- ⊙ **Health Check**: Verify NoStall API connectivity
- 🛟 **Local Fallback**: If NoStall API is unavailable, query local Ollama directly
- 🤝 **Fast Handshake Cache**: Reuses short-lived health checks to avoid repeated startup delays
- 🚦 **Health Light**: `HEALTHY / DEGRADED / FALLBACK / UNHEALTHY` status in panel UI

## Requirements

1. **NoStall API Server** running on `http://127.0.0.1:8000` (recommended)
   ```bash
   cd /path/to/no_stall_ai
   python api_server.py
   ```

2. **Ollama** running with at least one model (required for fallback mode)
   ```bash
   ollama serve
   ```

3. **VSCode** 1.75+

## Installation

### From Source

```bash
git clone https://github.com/nostall/nostall-vscode.git
cd nostall-vscode
npm install
```

Then in VSCode: `Ctrl+Shift+X` → "Install from VSIX" → select the extension folder

## Usage

### Open Panel
- **Keyboard**: `Ctrl+Shift+N` (or `Cmd+Shift+N` on macOS)
- **Command Palette**: `NoStall: Open NoStall Panel`

### Run Single Inference
1. Enter prompt
2. Select mode (Code/Analyze/Write/Auto)
3. Select model
4. Click **▶ Run**

Result will show:
- Generated text
- Latency (ms)
- Drift score (0-1, lower = more stable)
- Cache hit status
- Attempt number

### Run Parallel Inference
1. Enter prompt
2. Select mode
3. Click **⚡ Parallel**

Displays side-by-side results from:
- Qwen 2.5 Coder 1.5B
- Llama 3.2 1B
- DeepSeek Coder 1.3B

Perfect for comparing model outputs and stability.

### Check API Health
Click **⊙ Check Health** to verify NoStall API is responding.

## Configuration

### Change API URL

Edit `src/api_client.js`:

```javascript
const apiClient = new NoStallAPIClient('http://your-server:8000');
```

### Change Default Models

Edit `src/panel.js`, line ~150:

```javascript
<option value="your-model-name">Display Name</option>
```

## Architecture

```
VSCode Extension
    ↓ (WebView + Messages)
panel.js (Webview Manager)
    ↓
api_client.js (HTTP Client)
    ↓
NoStall API (http://127.0.0.1:8000)
    ↓
MiniAdapters
    ↓
Local LLM (Ollama)
```

## Modes Explained

| Mode | Temperature | Max Tokens | Use Case |
|------|------------|-----------|----------|
| **code** | 0.1-0.3 | 1024-1280 | Code generation (deterministic) |
| **analyze** | 0.3-0.5 | 512-768 | Code analysis & reasoning |
| **write** | 0.6-0.8 | 1500-2048 | Creative writing (varied) |
| **auto** | 0.7 | 512 | General purpose (default) |

## Drift Score

`drift` = Stability estimation (0-1)

- **0.0-0.2**: Excellent stability ✓
- **0.2-0.5**: Good stability ✓
- **0.5-0.8**: Fair stability ⚠
- **0.8-1.0**: Poor/error ✗

Lower drift = more reliable output.

## Performance

- **Cache Hit**: ~10ms response time
- **Cold Start (1.5B model)**: ~5-15s
- **Parallel Run (3 models)**: ~15-40s (concurrent)
- **Latency Variance**: <10% (stable)

## Troubleshooting

### "NoStall API is not responding"
- Ensure `python api_server.py` is running
- Check it's accessible at `http://127.0.0.1:8000`
- Verify firewall/network settings
- If unavailable, extension automatically falls back to local Ollama when possible

### "Model not found"
- Ensure model is available in Ollama: `ollama list`
- Pull model: `ollama pull qwen2.5-coder:1.5b-instruct`

### Slow first run
- Model is being loaded into memory
- Subsequent runs will be faster
- Check cache hits indicator

### High drift score
- Model output was unstable
- Try again or select different model
- Parallel mode helps identify best model

## Development

### Build
```bash
npm run compile
```

### Debug in VSCode
- Open extension folder
- Press `F5` to launch debug session
- Logs appear in "Debug Console"

### Key Files

- **extension.js** - Entry point, command registration
- **src/panel.js** - Webview UI manager
- **src/api_client.js** - NoStall API client
- **media/app.js** - Client-side controller
- **media/style.css** - UI styling

## Contributing

Issues and PRs welcome! 

## License

MIT

---

**Made with ❤️ by the NoStall Team**

*Bringing stable, local, open-source AI to every developer.*
