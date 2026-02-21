/**
 * NoStall VSCode Extension
 * 
 * Brings the NoStall AI OS interface to VSCode.
 * Provides GUI for stable local LLM inference, model selection, and monitoring.
 */

const vscode = require('vscode');
const path = require('path');
const { createPanel } = require('./src/panel');

/**
 * Activate the extension
 */
function activate(context) {
    console.log('[NoStall] Extension activated');

    // Command: Open NoStall Panel
    let openPanelCommand = vscode.commands.registerCommand('nostall.openPanel', () => {
        console.log('[NoStall] Opening panel...');
        createPanel(context.extensionUri);
    });

    // Command: Run NoStall on current selection (inline)
    let runInlineCommand = vscode.commands.registerCommand('nostall.runInline', async () => {
        console.log('[NoStall] Running inline...');
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showErrorMessage('No editor active');
            return;
        }

        const selection = editor.selection;
        const selectedText = editor.document.getText(selection);

        if (!selectedText) {
            vscode.window.showErrorMessage('No text selected');
            return;
        }

        // Open panel and auto-populate with selected text
        const panel = createPanel(context.extensionUri);
        if (panel) {
            panel.webview.postMessage({
                command: 'set-prompt',
                text: selectedText,
            });
        }
    });

    context.subscriptions.push(openPanelCommand);
    context.subscriptions.push(runInlineCommand);

    // Status bar button
    const statusBarItem = vscode.window.createStatusBarItem(
        vscode.StatusBarAlignment.Right,
        100
    );
    statusBarItem.command = 'nostall.openPanel';
    statusBarItem.text = '$(sparkle) NoStall';
    statusBarItem.tooltip = 'Open NoStall AI Panel (Ctrl+Shift+N)';
    statusBarItem.show();

    context.subscriptions.push(statusBarItem);

    console.log('[NoStall] Extension ready');
}

/**
 * Deactivate the extension
 */
function deactivate() {
    console.log('[NoStall] Extension deactivated');
}

module.exports = {
    activate,
    deactivate
};
