let period = 30, historyTicket = 0;
document.querySelectorAll("#periods button").forEach(button => {
  button.onclick = () => { period = parseInt(button.textContent); showTrend(active); };
});

function drawSeries(points) {
  const svg = $("chart");
  const w = Math.max(230, svg.clientWidth), h = 178;
  svg.setAttribute("viewBox", "0 0 "+w+" "+h);
  const add = (tag,attrs,label) => {
    const el = document.createElementNS("http://www.w3.org/2000/svg",tag);
    for (const [k,v] of Object.entries(attrs)) el.setAttribute(k,v);
    if (label) el.textContent = label;
    svg.append(el);
    return el;
  };
  const values = points.map(p=>p.price);
  const lo = Math.min(...values), hi = Math.max(...values);
  const t0 = Date.parse(points[0].day), t1 = Date.parse(points.at(-1).day);
  const label = (x,y,anchor,s) => add("text",{x,y,"text-anchor":anchor,fill:"#537167","font-size":12},s);
  for (const y of [18,78,138]) {
    add("line",{x1:85,x2:w-6,y1:y,y2:y,stroke:"#dcebe4","stroke-dasharray":"4 3"});
    if (hi!==lo || y===78) label(0,y+4,"start",Math.round(hi-(hi-lo)*(y-18)/120).toLocaleString("vi-VN"));
  }
  let previous;
  for (const p of points) {
    const t = Date.parse(p.day);
    const x = t1===t0 ? (w+80)/2 : 88+(w-96)*(t-t0)/(t1-t0);
    const y = hi===lo ? 78 : 18+120*(hi-p.price)/(hi-lo);
    if (previous && t-previous.t===86400000)
      add("line",{x1:previous.x,y1:previous.y,x2:x,y2:y,stroke:"#138561","stroke-width":2.4});
    const dot=add("circle",{cx:x,cy:y,r:points.length>45?2:4,fill:"#087657"});
    const title=document.createElementNS(svg.namespaceURI,"title");
    title.textContent=p.day+" · "+money(p.price);
    dot.append(title);
    previous={x,y,t};
  }
  const stamp=p=>p.day.split("-").reverse().join("/");
  label(86,168,"start",stamp(points[0]));
  if (t1!==t0) label(w-2,168,"end",stamp(points.at(-1)));
}

async function showTrend(model) {
  const id=++historyTicket;
  $("history").hidden=!model;
  if (!model) return;
  for (const b of document.querySelectorAll("#periods button"))
    b.setAttribute("aria-pressed",String(parseInt(b.textContent)===period));
  $("series").hidden=true;
  $("chart").replaceChildren();
  $("chart").style.display="none";
  $("daily").replaceChildren();
  $("delta").textContent="Đang đọc lịch sử…";
  for (const k of ["bounds","caption","refreshInfo"]) $(k).textContent="";
  try {
    const r=await fetch("/api/v1/market/history?"+new URLSearchParams({model:model.model,days:period}),{cache:"no-store"});
    if (!r.ok) throw Error();
    const d=await r.json();
    if (id!==historyTicket) return;
    const run=d.last_run;
    $("refreshInfo").textContent=run ? "Lần cào gần nhất · "+date(run.at)+" · "+
      (run.scope==="*"?"Tất cả phiên bản":run.scope)+" · "+
      ({ok:"Hoàn tất",partial:"Một số nguồn lỗi",failed:"Thất bại"}[run.status])+
      " · "+run.valid+"/"+run.total+" trang có giá hợp lệ" : "Chưa ghi nhận lần cào nào trên máy này.";
    const pts=d.points;
    $("delta").textContent= !pts.length ? "Chưa có ngày đủ nguồn" : pts.length===1 ?
      "Đã ghi nhận 1 ngày" : (d.change>0?"+":"")+money(d.change)+" ("+
      (d.percent>0?"+":"")+d.percent.toLocaleString("vi-VN")+"%)";
    if (!pts.length) return;
    $("bounds").textContent=pts.length===1 ? "Cần thêm một ngày đủ nguồn để so sánh." :
      "Thấp nhất "+money(d.minimum)+" · Cao nhất "+money(d.maximum);
    $("chart").style.display="block";
    drawSeries(pts);
    $("caption").textContent=pts.length+" ngày có giá trung vị từ ít nhất hai cửa hàng trong ngày. So sánh ngày đầu và cuối có dữ liệu. Ngày thiếu được để trống.";
    $("series").hidden=false;
    for (const p of [...pts].reverse()) {
      const row=$("daily").insertRow();
      for (const v of [p.day.split("-").reverse().join("/"),money(p.price),p.sources])
        row.insertCell().textContent=v;
    }
    $("download").onclick=()=>{
      const rows=pts.map(p=>[p.day,p.price,p.low,p.high,p.sources].join(","));
      const csv="\ufeffNgày,Trung vị VND,Thấp nhất,Cao nhất,Số nguồn\r\n"+rows.join("\r\n");
      const a=document.createElement("a");
      a.href=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
      a.download=model.model.replace(/[^a-z0-9]+/gi,"-")+"-"+period+"d.csv";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),5000);
    };
  } catch {
    if(id===historyTicket) $("delta").textContent="Không đọc được lịch sử. Hãy tải lại trang.";
  }
}
