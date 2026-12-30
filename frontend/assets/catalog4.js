(() => {
 const pane=document.getElementById("observations");
 pane.addEventListener("toggle",async()=>{
  if(!pane.open||pane.dataset.loaded)return;
  pane.dataset.loaded="yes";
  const add=(dest,tag,value)=>{let e=document.createElement(tag);e.textContent=value;dest.append(e);return e};
  try{
    const resp=await fetch("/api/v1/retail-observations");
    if(!resp.ok)throw Error();
    const data=await resp.json();
    add(pane,"p",data.variants+" phiên bản · "+data.items.length+" tin ngày 24/12/2026 · Giá tham khảo");
    const input=add(pane,"input","");input.placeholder="Tên máy, dung lượng, cửa hàng…";input.type="search";
    const select=add(pane,"select","");
    for(const v of ["Mọi tình trạng",...new Set(data.items.map(x=>x.condition))])add(select,"option",v);
    const list=add(pane,"div","");list.style.cssText="max-height:390px;overflow:auto";
    const draw=()=>{
    list.replaceChildren();
    const filtered=data.items.filter(x=>(!select.selectedIndex||select.value===x.condition)&&
      (x.model+" "+x.seller).toLowerCase().includes(input.value.toLowerCase().trim()));
    add(list,"p",filtered.length+" tin");
    for(const r of filtered){
      const line=add(list,"div","");line.style.cssText="padding:10px 0;border-top:1px solid #dde8df";
      const a=add(line,"a",r.model+" ↗");if(r.url.startsWith("https://"))a.href=r.url;
      a.target="_blank";a.rel="noopener noreferrer";
      add(line,"div",r.condition+" · "+r.price.toLocaleString("vi-VN")+" đ");
      add(line,"small",r.seller+" · "+(r.conflict?"Giá mâu thuẫn":r.stock==="out_of_stock"?"Hết hàng":"Chưa xác nhận tồn kho"));
    }
    };
    input.oninput=select.onchange=draw;draw();
    add(pane,"h3","Tình trạng nguồn trong lần cập nhật gần nhất");
    for(const [shop,row] of Object.entries(data.stats))
    add(pane,"div",shop+" · "+row.success_pct+"% đọc được · "+(row.issues||0)+"/"+row.total+" tin lỗi hoặc cảnh báo");
  }catch{add(pane,"p","Chưa đọc được danh mục.")}
  });
})();
