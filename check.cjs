// Exercise the compiled command handlers against the real CLI with a mocked VS Code window.
const assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),os=require('node:os'),Module=require('node:module')
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ds-vscode-'))
const exe=path.resolve(process.argv[2])
const commands={},opened=[],errors=[],notices=[]
let files=[],token
const v={workspace:{isTrusted:false,workspaceFolders:[{uri:{fsPath:dir}}],getConfiguration:()=>({get:()=>exe})},
 window:{activeTextEditor:{document:{uri:{fsPath:path.join(dir,'schemas','1-2.sql')}}},
 createOutputChannel:()=>({show(){},append(){}}),registerTreeDataProvider(){},showErrorMessage:m=>errors.push(m),
 showOpenDialog:async()=>[{fsPath:files.shift()}],showTextDocument:x=>opened.push(x),
 withProgress:async(opts,fn)=>fn({}, {onCancellationRequested:f=>token=f})},
 ProgressLocation:{Notification:1},Uri:{file:x=>x,parse:x=>x},env:{openExternal:x=>notices.push(x)},
 Diagnostic:class{},Range:class{},languages:{createDiagnosticCollection:()=>({clear(){},set(){}})},
 commands:{registerCommand:(name,fn)=>commands[name]=fn}}
const original=Module._load
Module._load=function(id,...args){return id==='vscode'?v:original.call(this,id,...args)}
require('./extension.js').activate({subscriptions:[]})
Module._load=original
async function main(){
 assert.equal(Object.keys(commands).length,7)
 await commands['datasurvive.c0']()
 assert.equal(token,undefined)
 v.workspace.isTrusted=true
 require('node:child_process').execFileSync(exe,['init','--example'],{cwd:dir})
 for(let i of [0,1,2,4,6,5]){
   if(i===5)fs.copyFileSync(path.resolve('datasurvive/example/B.sql'),path.join(dir,'schemas/1-2.sql'))
   files=['1.json','2.json'].map(n=>path.join(dir,'schemas',n))
   await commands['datasurvive.c'+i]()
   assert.deepEqual(errors,[])
   console.log(i,'passed')
 }
 assert(opened.some(x=>x.endsWith('candidate.diff')))
 assert(fs.existsSync(path.join(dir,'reports','timeline-1-week.json')))
 console.log('Trust guard and 6 commands passed using CLI. Editor host and dashboard command excluded.')
}
main().catch(e=>{console.error(e);process.exitCode=1})
