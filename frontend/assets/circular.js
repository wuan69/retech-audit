function renderCircular(c) {
  const panel=document.getElementById("reusePanel");
  panel.replaceChildren();
  panel.hidden=!c;
  if(!c)return;
  const add=(tag,text,parent=panel)=>{
    const el=document.createElement(tag);el.textContent=text;parent.append(el);return el;
  };
  const money=n=>n==null?"Chưa đủ báo giá":n.toLocaleString("vi-VN")+" đ";
  add("small",c.demo?"KỊCH BẢN MẪU":"ĐÁNH GIÁ THAM KHẢO");
  add("h2",c.action);
  const grid=add("div","");
  grid.className="reuseGrid";
  for(const [label,n] of [["Sức khỏe",c.health_score],["Tái sử dụng",c.reuse_score],["Tin cậy",c.confidence]]){
    const box=add("div","",grid);
    add("small",label,box); add("strong",n==null?"—":n+"/100",box);
    const meter=add("meter","",box);meter.max=100;meter.value=n||0;meter.hidden=n==null;meter.setAttribute("aria-label",label);
  }
  for(const flag of c.flags) add("div","• "+flag).className="reviewFlag";
  if(c.repair_vnd!==0)add("p","Sửa chữa tham khảo · "+money(c.repair_vnd));
  if(c.resale)add("p","ML giao dịch · "+money(c.resale.vnd)+" · MAE "+money(c.resale.mae)+" · "+c.resale.count+" giao dịch");
  const env=c.environment;
  const box=add("details","");add("summary","Chỉ số đo và môi trường",box);
  for(const line of c.metrics)add("div",line,box);
  function source(text,url){
    if(!url||!/^https:\/\/(support|www)\.apple\.com\//.test(url))return;
    const a=add("a",text,box);a.href=url;a.target="_blank";a.rel="noopener noreferrer";
  }
  if(env.mass_g)source("Khối lượng có thể trì hoãn thải bỏ · "+env.mass_g+" g ↗",env.mass_url);
  else add("div","Khối lượng · Chưa có nguồn",box);
  if(env.production_kg!=null){
    source("Sản xuất máy thay thế · "+env.production_kg+" kg CO₂e ↗",env.source);
    add("small","Kịch bản thay thế một máy mới tương đương",box);
    const label=add("label","Phát thải sửa chữa giả định (kg CO₂e)",box);
    const field=add("input","",label);
    field.type="number";field.min="0";field.step="any";field.placeholder="Chưa có dữ liệu";
    const out=add("output","",box);
    field.oninput=()=>{out.textContent=field.value!==""&&field.validity.valid?
      "Chênh lệch giả định · "+(env.production_kg-field.valueAsNumber).toFixed(2)+" kg CO₂e":"Chưa tính chênh lệch"};
    field.oninput();
  }else add("div","CO₂e sản xuất · Chưa có nguồn khớp",box);
  const review=add("label","Giả định sau kiểm tra kỹ thuật",box);
  const pick=add("select","",review);
  for(const label of ["Chưa có","Có thể sửa","Không thể sửa, còn linh kiện dùng được","Không thể sửa hoặc lấy linh kiện"])add("option",label,pick);
  const recommendation=add("output","",box);
  pick.onchange=()=>{recommendation.textContent=["","Kịch bản · Sửa chữa để dùng lại","Kịch bản · Thu hồi linh kiện","Kịch bản · Chuyển đến điểm thu hồi rác điện tử"][pick.selectedIndex]};
}
