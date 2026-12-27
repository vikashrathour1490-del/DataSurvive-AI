"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.activate = activate;
const v = require('vscode'), cp = require('node:child_process'), path = require('node:path'), fs = require('node:fs');
function activate(context) {
    const cmds = require('./package.json').contributes.commands, log = v.window.createOutputChannel('DataSurvive'), diag = v.languages.createDiagnosticCollection('datasurvive');
    context.subscriptions.push(log, diag, v.window.registerTreeDataProvider('datasurvive.tasks', { getChildren: () => cmds, getTreeItem: (x) => ({ label: x.title, command: x }) }));
    cmds.forEach((x, i) => context.subscriptions.push(v.commands.registerCommand(x.command, async () => {
        if (!v.workspace.isTrusted)
            return;
        const dir = v.workspace.workspaceFolders?.[0]?.uri.fsPath;
        if (!dir)
            return v.window.showErrorMessage('Open a trusted project folder');
        const exe = v.workspace.getConfiguration('datasurvive').get('executable');
        if (exe !== 'datasurvive' && !path.isAbsolute(exe))
            return v.window.showErrorMessage('Use an absolute CLI path');
        let sql = v.window.activeTextEditor?.document.uri.fsPath;
        const pick = async (title) => (await v.window.showOpenDialog({ title, filters: { Room: ['json'] }, defaultUri: v.Uri.file(path.join(dir, 'schemas')) }))?.[0]?.fsPath;
        let args = [['test', '--all-versions'], ['analyze'], ['test'], ['dashboard'], ['scan'], ['suggest-fix'], ['timeline']][i];
        if ([1, 4, 5].includes(i)) {
            if (i !== 1 && v.window.activeTextEditor?.document.isDirty)
                return v.window.showErrorMessage('Save the migration before testing');
            if (i !== 1 && (!sql?.endsWith('.sql') || !sql.startsWith(dir + path.sep)))
                return v.window.showErrorMessage('Open a saved SQL migration in this project');
            const old = await pick('Source Room export');
            if (!old)
                return;
            const target = await pick('Target Room export');
            if (!target)
                return;
            args.push('--old', old, '--new', target);
            if (i !== 1)
                args.push('--sql', sql);
        }
        await v.window.withProgress({ location: v.ProgressLocation.Notification, title: 'DataSurvive · ' + x.title, cancellable: true }, (_, token) => new Promise(resolve => {
            const child = cp.spawn(exe, args, { cwd: dir, shell: false, windowsHide: true });
            let cancelled = false, failed = false;
            token.onCancellationRequested(() => { cancelled = true; child.kill(); });
            diag.clear();
            log.show(true);
            child.stdout.on('data', (b) => log.append(b.toString()));
            child.stderr.on('data', (b) => { log.append(b.toString()); if (i === 3 && b.toString().includes('Uvicorn running'))
                v.env.openExternal(v.Uri.parse('http://127.0.0.1:8765')); });
            child.on('error', () => { failed = true; v.window.showErrorMessage('Install DataSurvive or configure datasurvive.executable'); resolve(); });
            child.on('close', (code) => {
                resolve();
                if (failed || cancelled)
                    return;
                if (code !== 0) {
                    v.window.showErrorMessage('DataSurvive check failed. See output.');
                    if (i === 4 || i === 5)
                        diag.set(v.Uri.file(sql), [new v.Diagnostic(new v.Range(0, 0, 0, 1), 'Migration failed verification. See DataSurvive output.')]);
                }
                const file = path.join(dir, 'reports', i === 5 ? 'candidate.diff' : 'latest.json');
                if ([1, 4, 5].includes(i) && code !== 2 && fs.existsSync(file) && (i !== 5 || code === 0))
                    v.window.showTextDocument(v.Uri.file(file));
            });
        }));
    })));
}
