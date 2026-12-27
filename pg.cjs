const {PGlite}=require(process.argv[2])
const lines=require('node:readline').createInterface({input:process.stdin})
async function main(){
 const db=new PGlite()
 try{
  for await(const line of lines){
   try{
    const results=await db.exec(JSON.parse(line))
    const rows=results.flatMap(res=>res.rows.map(row=>Object.values(row).map(v=>v??'null').join('|')))
    console.log(JSON.stringify({rows:rows.join('\n')}))
   }catch(e){console.log(JSON.stringify({error:e.code||'failed'}))}
  }
 }finally{await db.close()}
}
main().catch(()=>process.exit(1))
