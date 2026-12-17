type Cell=string|number
export type Sheet=[string,Cell[][]]
function safe(value:Cell){
 if(typeof value==='number')return value
 return String(value??'').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g,'')
  .replace(/(password|token|secret|authorization|cookie|api[_-]?key)\s*[:=]\s*(?:Bearer\s+)?[^\s,;]+/gi,'$1=***').slice(0,32767)
}
export async function downloadBook(title:string,sheets:Sheet[]){
 const {Workbook}=await import('exceljs')
 const book=new Workbook()
 for(const [name,rows] of sheets){
  const sheet=book.addWorksheet(name,{views:[{state:'frozen',ySplit:1}]})
  for(const values of rows){
   // ExcelJS serializes strings as text, never as formula objects.
   const row=sheet.addRow(values.map(safe))
   row.alignment={vertical:'middle',wrapText:true}
   if(row.number===1){
    row.height=24
    row.font={bold:true,color:{argb:'FFFFFFFF'}}
    row.fill={type:'pattern',pattern:'solid',fgColor:{argb:'FF3546AB'}}
   }
  }
  rows[0].forEach((_,i)=>{sheet.getColumn(i+1).width=Math.min(48,Math.max(14,...rows.slice(0,200).map(r=>String(r[i]).length*1.7+4)))})
  sheet.autoFilter={from:{row:1,column:1},to:{row:1,column:rows[0].length}}
 }
 const url=URL.createObjectURL(new Blob([await book.xlsx.writeBuffer()],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}))
 const a=document.createElement('a')
 a.href=url;a.download=title.replace(/[\\/:*?"<>|]/g,'_')+'.xlsx'
 a.click()
 setTimeout(()=>URL.revokeObjectURL(url),30000)
}
export function printReport(title:string,sheets:Sheet[]){
 const w=window.open('','_blank')
 if(!w)throw Error('popup blocked')
 w.opener=null
 const d=w.document
 d.title=String(safe(title))
 const style=d.createElement('style')
 style.textContent='@page{size:A4 landscape;margin:12mm}body{font:12px system-ui;color:#18243d}h2{color:#3546ab;break-after:avoid}table{width:100%;border-collapse:collapse}th,td{border:1px solid #bec7db;padding:6px;text-align:left;overflow-wrap:anywhere}tr{break-inside:avoid}thead{display:table-header-group}th{background:#eff2ff}'
 d.head.append(style)
 const heading=d.createElement('h1')
 heading.textContent=d.title
 d.body.append(heading)
 for(const [name,rows] of sheets){
  const h=d.createElement('h2')
  h.textContent=name
  const t=d.createElement('table')
  const head=t.createTHead(),body=t.createTBody()
  rows.forEach((cells,index)=>{
   const tr=(index?body:head).insertRow()
   for(const v of cells){
    const cell=d.createElement(index?'td':'th')
    cell.textContent=String(safe(v))
    tr.append(cell)
   }
  })
  d.body.append(h,t)
 }
 w.focus()
 w.print()
}
