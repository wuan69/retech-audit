/* KHMT2: standalone hardware test. Audio stays in temporary browser memory. No coordinates are retained. */
(function (global) {
  "use strict";
  const COLORS = ["#ff0000", "#00ff00", "#0000ff", "#ffffff", "#000000"];
  const KEYS = ["touch", "deadPixel", "speaker", "mic", "orientation", "location"];
  function newState() { return Object.fromEntries(KEYS.map(k => [k, null])); }
  function buildClientInput(model, state) {
    if (typeof model !== "string" || !model.trim()) throw new Error("Chọn dòng máy trước.");
    if (KEYS.some(k => typeof state[k] !== "boolean")) throw new Error("Chưa đủ kết quả kiểm định. Không được coi chưa test là đạt hoặc lỗi.");
    return { phone_model: model.trim(), screen_touch_ok: state.touch, screen_dead_pixel: state.deadPixel,
      speaker_mic_ok: state.speaker && state.mic, gyro_gps_ok: state.orientation && state.location };
  }
  const statusText = value => value === null ? "Chưa xác định" : value ? "Đạt" : "Không đạt";
  // Local-only observations. The client contract still has five fields.
  function analyseFrame({data, width, height}) {
    const gray = new Float32Array(width*height);
    let sum=0, variance=0, total=0;
    for (let i=0; i<gray.length; i++) {
      const j=4*i;
      gray[i]=.299*data[j]+.587*data[j+1]+.114*data[j+2];
      sum+=gray[i];
    }
    // Variance of the Laplacian on a fixed-size sample. Texture and light matter.
    for (let y=1; y<height-1; y++) for (let x=1; x<width-1; x++) {
      const i=y*width+x;
      const lap=4*gray[i]-gray[i-1]-gray[i+1]-gray[i-width]-gray[i+width];
      variance+=lap*lap;
      total+=lap;
    }
    const n=(width-2)*(height-2);
    const brightness=Math.round(sum/gray.length);
    const detail=Math.round(Math.max(0,variance/n-(total/n)**2));
    const hint=brightness<45 ? "Ảnh tối, tăng ánh sáng rồi thử lại." :
      brightness>225 ? "Ảnh quá sáng, tránh nguồn sáng trực tiếp." :
      detail<75 ? "Ít chi tiết hoặc ảnh mờ. Thử chụp chữ in và giữ máy vững." :
      "Có chi tiết. Hãy xem chữ có rõ, hình có sọc hoặc đốm lạ không.";
    return {brightness,detail,hint};
  }

  class CameraTest {
    constructor(root, notify) {
      this.root=root;
      this.notify=notify;
      this.version=0;
      this.labels={environment:"Camera sau",user:"Camera trước"};
      root.innerHTML=`
        <h2>5. Camera <small>· Kiểm tra bổ sung</small></h2>
        <p data-cam="results" aria-live="polite"></p>
        <p>Chụp chữ in ở nơi đủ sáng. Đưa máy gần rồi ra xa để xem chữ có rõ trở lại. Kiểm tra từng mặt máy.</p>
        <button type="button" data-cam="environment">Mở camera sau</button>
        <button type="button" data-cam="user">Mở camera trước</button>
        <p data-cam="message" role="status"></p>
        <video data-cam="live" muted autoplay playsinline hidden style="width:100%;max-height:48vh;background:#102e2a;border-radius:14px"></video>
        <canvas data-cam="still" aria-label="Ảnh chụp thử" hidden style="width:100%;max-height:48vh;object-fit:contain;border-radius:14px"></canvas>
        <div data-cam="controls" hidden>
          <button type="button" data-cam="torch" aria-pressed="false">Bật đèn</button>
          <button type="button" data-cam="focus">Lấy nét tự động</button>
          <label data-cam="zoomBox" hidden>Zoom <input aria-label="Zoom camera" data-cam="zoom" type="range" style="max-width:55%;vertical-align:middle"><output data-cam="factor"></output></label>
          <p><small data-cam="options"></small></p>
          <button type="button" class="primary" data-cam="snap">Chụp thử</button>
        </div>
        <div data-cam="review" hidden>
          <p data-cam="metrics"></p>
          <p>Chỉ xác nhận khi đúng mặt camera. Chỉ số phụ thuộc cảnh và ánh sáng.</p>
          <button type="button" class="primary" data-cam="pass">Ảnh rõ, đạt</button>
          <button type="button" data-cam="fail">Có lỗi sau khi thử lại</button>
          <button type="button" data-cam="again">Chụp lại</button>
        </div>
        <button type="button" data-cam="stop" hidden>Đóng và xóa ảnh thử</button>
        <p><small>Ảnh chỉ dùng tại máy, được xóa khi xác nhận hoặc đóng. Kết quả camera chưa tính vào giá và QR.</small></p>`;
      this.ui=Object.fromEntries([...root.querySelectorAll("[data-cam]")].map(el=>[el.dataset.cam,el]));
      const u=this.ui;
      u.live.muted=true;
      for (const side of Object.keys(this.labels)) u[side].onclick=()=>this.start(side);
      u.stop.onclick=()=>this.stop("Đã đóng camera và xóa ảnh thử.");
      u.snap.onclick=()=>this.capture();
      u.again.onclick=()=>this.start(this.side);
      u.pass.onclick=()=>this.confirm(true);
      u.fail.onclick=()=>this.confirm(false);
      u.torch.onclick=()=>this.adjust("torch",u.torch.getAttribute("aria-pressed")!=="true");
      u.zoom.onchange=()=>this.adjust("zoom",Number(u.zoom.value));
      u.focus.onclick=()=>this.adjust("focusMode",this.focusMode);
      this.onHide=()=>{if(document.hidden && this.side)this.stop("Đã đóng camera khi rời trang.");};
      document.addEventListener("visibilitychange",this.onHide);
      this.reset();
    }
    reset(){
      this.stop();
      this.result={environment:null,user:null};
      this.ids={};
      this.update();
    }
    update(){
      this.ui.results.textContent=Object.keys(this.labels).map(k=>this.labels[k]+" · "+statusText(this.result[k])).join(" | ");
    }
    release(){
      clearTimeout(this.timeout);
      this.version++;
      const video=this.ui.live;
      video.onplaying=null;
      if(this.stream) this.stream.getTracks().forEach(t=>t.stop());
      this.stream=null;
      this.track=null;
      video.pause(); video.srcObject=null; video.hidden=true;
      this.ui.controls.hidden=true;
    }
    stop(message=""){
      this.release();
      this.side=null;
      const u=this.ui;
      u.still.width=u.still.height=0;
      u.still.hidden=u.review.hidden=u.stop.hidden=true;
      u.metrics.textContent="";
      u.message.textContent=message;
    }
    destroy(){
      document.removeEventListener("visibilitychange",this.onHide);
      this.stop();
      this.root.replaceChildren();
    }
    async start(side){
      this.stop();
      const u=this.ui;
      this.side=side;
      this.result[side]=null;
      delete this.ids[side];
      this.update(); this.notify();
      if(!global.isSecureContext || !navigator.mediaDevices?.getUserMedia){
        this.stop("Cần HTTPS hoặc localhost và trình duyệt hỗ trợ camera."); return;
      }
      const version=this.version;
      u.stop.hidden=false;
      u.message.textContent="Đang mở "+this.labels[side].toLowerCase()+"… Hãy cấp quyền camera.";
      this.timeout=setTimeout(()=>this.stop("Mở camera quá lâu. Kiểm tra quyền rồi thử lại."),25000);
      try{
        const stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{exact:side}},audio:false});
        if(version!==this.version){stream.getTracks().forEach(t=>t.stop());return;}
        this.stream=stream;
        const track=this.track=stream.getVideoTracks()[0];
        const settings=track.getSettings?.()||{};
        const other=side==="user"?"environment":"user";
        if((settings.facingMode && settings.facingMode!==side) ||
           (settings.deviceId && settings.deviceId===this.ids[other])){
          this.stop("Không phân biệt được hai camera. Chưa ghi nhận kết quả.");return;
        }
        this.currentId=settings.deviceId;
        track.onended=()=>{if(version===this.version)this.stop("Camera bị ngắt. Hãy mở lại.");};
        u.live.hidden=false;
        u.live.style.transform=side==="user"?"scaleX(-1)":"none";
        u.live.srcObject=stream;
        await u.live.play();
        if(version!==this.version)return;
        clearTimeout(this.timeout);
        u.message.textContent=this.labels[side]+" · Kiểm tra đúng hướng trước khi chụp.";
        this.configure();
        u.controls.hidden=false;
      }catch(e){
        if(version!==this.version)return;
        const errors={NotAllowedError:"Chưa cấp quyền. Cho phép camera rồi thử lại.",
          NotFoundError:"Chưa tìm thấy camera yêu cầu.",OverconstrainedError:"Không chọn được đúng mặt camera.",
          NotReadableError:"Camera có thể đang được ứng dụng khác sử dụng."};
        this.stop((errors[e.name]||"Không thể mở camera.")+" Chưa kết luận lỗi phần cứng.");
      }
    }
    configure(){
      const u=this.ui,t=this.track;
      let caps={};
      try{if(t.applyConstraints)caps=t.getCapabilities?.()||{};}catch{}
      const settings=t.getSettings?.()||{};
      u.torch.hidden=!(caps.torch===true||caps.torch?.includes?.(true));
      u.torch.setAttribute("aria-pressed",String(!!settings.torch));
      u.torch.textContent=settings.torch?"Tắt đèn":"Bật đèn";
      this.focusMode=["single-shot","continuous"].find(m=>caps.focusMode?.includes(m));
      u.focus.hidden=!this.focusMode;
      const z=caps.zoom;
      u.zoomBox.hidden=!(z && z.max>z.min);
      if(!u.zoomBox.hidden){
        Object.assign(u.zoom,{min:z.min,max:z.max,step:z.step||.1,value:settings.zoom??z.min});
        u.factor.textContent=" "+u.zoom.value+"×";
      }
      for(const el of [u.zoom,u.focus,u.torch])el.disabled=false;
      const missing=[u.torch.hidden?"đèn":"",u.zoomBox.hidden?"zoom":"",u.focus.hidden?"lấy nét":""].filter(Boolean);
      u.options.textContent=missing.length?"Trình duyệt không cho điều khiển "+missing.join(", ")+".":"Đèn dùng chế độ chiếu sáng liên tục.";
    }
    async adjust(key,value){
      const version=this.version,t=this.track,u=this.ui;
      if(!t)return;
      for(const el of [u.zoom,u.focus,u.torch])el.disabled=true;
      try{
        await t.applyConstraints({advanced:[{[key]:value}]});
        if(version!==this.version)return;
        const actual=t.getSettings?.()[key];
        this.configure();
        u.options.textContent=key==="focusMode"?"Di chuyển máy gần và xa để tự kiểm tra độ rõ.":
          actual===value?"Đã điều chỉnh. Kiểm tra hình ảnh trực tiếp.":"Trình duyệt chưa xác nhận thay đổi.";
      }catch{
        if(version!==this.version)return;
        this.configure();
        u.options.textContent="Chưa điều chỉnh được. Vẫn có thể chụp thử.";
      }
    }
    capture(){
      const u=this.ui,v=u.live,c=u.still;
      if(!this.track || v.readyState<2 || !v.videoWidth || !v.videoHeight){
        u.message.textContent="Đợi camera hiển thị hình rồi chụp lại.";return;
      }
      try{
        const scale=Math.min(1,1280/Math.max(v.videoWidth,v.videoHeight));
        c.width=Math.round(v.videoWidth*scale); c.height=Math.round(v.videoHeight*scale);
        c.getContext("2d").drawImage(v,0,0,c.width,c.height);
        const sample=document.createElement("canvas"), size=Math.min(c.width,c.height);
        sample.width=sample.height=240;
        const ctx=sample.getContext("2d");
        ctx.drawImage(c,(c.width-size)/2,(c.height-size)/2,size,size,0,0,240,240);
        const m=analyseFrame(ctx.getImageData(0,0,240,240));
        this.release();
        u.still.hidden=u.review.hidden=false;
        u.message.textContent=this.labels[this.side]+" · Ảnh thử · Đã tắt camera";
        u.metrics.textContent=`Vùng giữa ảnh · Độ sáng ${m.brightness}/255 · Chỉ số chi tiết ${m.detail}. ${m.hint}`;
      }catch{this.stop("Chưa đọc được khung hình. Hãy mở lại camera.");}
    }
    confirm(ok){
      if(!this.side || this.ui.review.hidden)return;
      const side=this.side;
      this.result[side]=ok;
      this.ids[side]=this.currentId;
      this.stop(this.labels[side]+" · "+statusText(ok)+". Đã xóa ảnh thử.");
      this.update(); this.notify();
    }
  }

  class HardwareTest {
    constructor(root, onChange = () => {}) {
      if (!root) throw new Error("Missing hardware test container");
      this.root = root; this.onChange = onChange; this.state = newState(); this.cells = new Set();
      this.cols = 6; this.rows = 10; this.colorIndex = 0; this.cleanups = new Set(); this.disposed = false;
      this.root.innerHTML = `
        <section class="rt-step"><h2>1. Cảm ứng <small data-status="touch"></small></h2>
        <p>Vuốt chậm qua từng ô cho đến khi tất cả ô đổi màu.</p>
        <button type="button" class="primary" data-action="touchFull">Kiểm tra toàn màn hình</button>
        <p>Mở toàn màn hình hoặc xoay ngang/dọc sẽ bắt đầu lại từ 0/60. Đủ 60 ô sẽ tự trở về. Giữ yên 1 giây rồi thả để thoát sớm.</p>
        <div data-el="touchStage">
          <canvas data-el="canvas" aria-label="Lưới kiểm tra cảm ứng"></canvas>
        </div>
        <p data-el="touchCount" aria-live="polite"></p>
        <button data-action="touchReset">Thử lại</button><button data-action="touchFail">Xác nhận có vùng liệt sau khi thử lại</button></section>
        <section class="rt-step"><h2>2. Màn hình <small data-status="deadPixel"></small></h2>
        <p>Chạm để chuyển qua 5 màu. Giữ yên 1 giây rồi thả để thoát sớm. Website không tự phát hiện điểm chết hoặc ám màn.</p>
        <button data-action="screenStart">Bắt đầu 5 màu</button>
        <div data-el="screen" role="button" tabindex="0" hidden></div>
        <button data-action="screenPass" disabled>Không thấy lỗi</button><button data-action="screenFail" disabled>Có điểm chết/ám màn</button></section>
        <section class="rt-step"><h2>3. Loa / Mic</h2>
        <p>Loa: <small data-status="speaker"></small> | Mic: <small data-status="mic"></small></p>
        <p>Ngắt tai nghe và Bluetooth, đặt âm lượng vừa phải. Nghe lần lượt âm trầm, trung và cao.</p>
        <button data-action="play">Phát 3 âm</button><button data-action="speakerPass" disabled>Nghe rõ</button><button data-action="speakerFail" disabled>Không nghe / rè (đã thử lại)</button>
        <p data-el="audioMsg" aria-live="polite"></p>
        <p>Nói trong 5 giây. Bản thu chỉ nằm trên máy, được xóa khi thu lại, đặt lại hoặc rời trang.</p>
        <canvas data-el="wave" width="600" height="120" hidden style="width:100%;border-radius:10px"></canvas>
        <audio hidden controls playsinline data-el="recording" style="width:100%"></audio>
        <button data-action="mic">Kiểm tra mic (5 giây)</button><button data-action="micPass" disabled>Mic thu được tiếng nói</button><button data-action="micFail" disabled>Mic không đạt (đã thử lại)</button>
        <p data-el="micMsg" aria-live="polite"></p></section>
        <section class="rt-step"><h2>4. Cảm biến xoay / định vị</h2>
        <p>Xoay: <small data-status="orientation"></small> | Định vị: <small data-status="location"></small></p>
        <button data-action="orientation">Bắt đầu xoay máy</button><button data-action="orientationFail" disabled>Xác nhận xoay không đạt</button>
        <p>Nghiêng từ từ theo hai hướng, mỗi hướng ít nhất 15°.</p>
        <label>Trước / sau <progress data-el="pitch" max="15" value="0"></progress></label><br>
        <label>Trái / phải <progress data-el="roll" max="15" value="0"></progress></label>
        <p data-el="orientationMsg" aria-live="polite"></p>
        <button data-action="location">Kiểm tra định vị</button><button data-action="locationFail" disabled>Xác nhận định vị không đạt</button>
        <p data-el="locationMsg" aria-live="polite"></p>
        <p>Định vị trình duyệt có thể dùng Wi-Fi/mạng; không chứng minh GPS vật lý hoạt động.</p></section>
        <section class="rt-step" data-el="camera"></section>
        <section class="rt-step"><button data-action="reset">Đặt lại toàn bộ</button></section>`;
      this.camera=new CameraTest(this.el("camera"),()=>this.refresh());
      this.canvas = this.el("canvas"); this.ctx = this.canvas.getContext("2d");
      this.canvas.style.cssText = "width:100%;height:340px;display:block;touch-action:none;user-select:none;";
      this.el("screen").style.cssText = "position:fixed;inset:0;z-index:10000;display:none;outline:none;touch-action:none;user-select:none;-webkit-touch-callout:none;";
      this.click = event => { const name = event.target.closest("[data-action]")?.dataset.action; if (name) this.action(name); };
      this.root.addEventListener("click", this.click);
      this.stage = this.el("touchStage");
      this.screen = this.el("screen");
      this.stage.tabIndex = -1;
      this.onFullscreen = () => {
        const active = document.fullscreenElement;
        if (active === this.stage || active === this.screen) {
          if (this.surface !== active) { document.exitFullscreen().catch(() => {}); return; }
          this.nativeFull = true;
          if (this.expanded) this.resize();
        } else if (this.nativeFull) this.leaveTest();
      };
      this.onKey = e => {
        if (!this.surface) return;
        if (e.key === "Escape") this.leaveTest();
        if (this.surface === this.screen && ["Enter", " "].includes(e.key)) {
          e.preventDefault();
          if (!e.repeat) this.action("nextColor");
        }
      };
      this.gesture = e => {
        if (!this.surface || !e.isPrimary) return;
        if (e.type === "pointerdown") {
          this.press = {x:e.clientX, y:e.clientY, time:e.timeStamp, id:e.pointerId};
          e.target.setPointerCapture?.(e.pointerId);
          return;
        }
        const start = this.press;
        if (!start || start.id !== e.pointerId) return;
        if (Math.hypot(e.clientX-start.x, e.clientY-start.y) > 12) start.moved = true;
        if (e.type === "pointermove") return;
        this.press = null;
        if (e.type !== "pointerup") return;
        if (this.expanded && this.state.touch === true) this.closeTouch();
        else if (!start.moved && e.timeStamp-start.time >= 1000) this.leaveTest();
        else if (!start.moved && this.surface === this.screen) this.action("nextColor");
      };
      for (const node of [this.canvas, this.screen]) {
        for (const type of ["pointerdown","pointermove","pointerup","pointercancel"]) node.addEventListener(type,this.gesture);
        node.oncontextmenu = () => !this.surface;
      }
      document.addEventListener("fullscreenchange", this.onFullscreen);
      document.addEventListener("keydown", this.onKey);
      this.onPointer = event => {
        if (this.preview) return;
        const previous = this.cells.size;
        if (event.type === "pointerdown") { this.canvas.setPointerCapture?.(event.pointerId); }
        else if (!this.canvas.hasPointerCapture?.(event.pointerId) && !event.buttons) return;
        const rect = this.canvas.getBoundingClientRect();
        const samples = event.getCoalescedEvents?.() || [];
        for (const sample of [...samples, event]) {
          const x = Math.floor((sample.clientX - rect.left) / rect.width * this.cols);
          const y = Math.floor((sample.clientY - rect.top) / rect.height * this.rows);
          if (x >= 0 && x < this.cols && y >= 0 && y < this.rows) this.cells.add(y * this.cols + x);
        }
        if (previous === this.cells.size) return;
        this.draw();
        if (this.cells.size === this.rows * this.cols) this.set("touch", true);
      };
      this.canvas.addEventListener("pointerdown", this.onPointer); this.canvas.addEventListener("pointermove", this.onPointer);
      this.resize = () => { const r = this.canvas.getBoundingClientRect(); const dpr = global.devicePixelRatio || 1;
        if (this.expanded) {
          const landscape = r.width > r.height;
          if (this.landscape !== undefined && this.landscape !== landscape) {
            this.cells.clear();
            this.set("touch", null);
          }
          this.landscape = landscape;
        }
        this.canvas.width = Math.round(r.width * dpr); this.canvas.height = Math.round(r.height * dpr); this.draw(); };
      global.addEventListener("resize", this.resize); this.resize(); this.refresh();
      this.pagehide = () => { this.leaveTest(); this.stopAll(); }; global.addEventListener("pagehide", this.pagehide);
    }
    el(name) { return this.root.querySelector(`[data-el="${name}"]`); }
    button(name) { return this.root.querySelector(`[data-action="${name}"]`); }
    msg(name, value) { this.el(name).textContent = value; }
    set(key, value) { if (!this.disposed) { this.state[key] = value; this.refresh(); } }
    getStatus() { return { ...this.state }; }
    getCameraStatus() {
      return {front_camera_ok:this.camera.result.user, rear_camera_ok:this.camera.result.environment};
    }
    getClientInput(model) { return buildClientInput(model, this.state); }
    refresh() {
      for (const key of KEYS) {
        const target = this.root.querySelector(`[data-status="${key}"]`);
        target.textContent = key === "deadPixel" && this.state[key] !== null ? (this.state[key] ? "Có lỗi" : "Không thấy lỗi") : statusText(this.state[key]);
      }
      this.onChange(this.getStatus());
    }
    leaveTest() {
      if (this.expanded) this.closeTouch();
      else if (this.surface === this.screen) this.screenHide();
    }
    enterSurface(node) {
      if(this.camera.stream)this.camera.stop("Đã tắt camera khi mở toàn màn hình.");
      this.surface = node;
      this.locked = [document.documentElement, document.body].map(node => {
        const old = node.style.overflow;
        node.style.overflow = "hidden";
        return [node, old];
      });
      node.focus({preventScroll:true});
      if (node.requestFullscreen && document.fullscreenEnabled) {
        node.requestFullscreen({navigationUI:"hide"}).catch(() => {});
      }
    }
    exitSurface() {
      if (!this.surface) return;
      if (document.fullscreenElement === this.surface) document.exitFullscreen().catch(() => {});
      this.surface = this.press = null;
      this.nativeFull = false;
      for (const [node, old] of this.locked) node.style.overflow = old;
    }
    openTouch() {
      if (this.surface) return;
      this.expanded = true;
      this.landscape = undefined;
      this.stage.style.cssText = "position:fixed;inset:0;z-index:10001;outline:none;background:#102e2a;touch-action:none;overscroll-behavior:none;user-select:none;-webkit-touch-callout:none;";
      this.canvas.style.height = "100%";
      this.enterSurface(this.stage);
      this.action("touchReset");
      this.resize();
    }
    closeTouch() {
      if (!this.expanded) return;
      this.expanded = false;
      this.exitSurface();
      this.stage.removeAttribute("style");
      this.canvas.style.height = "340px";
      this.preview = this.cells.size > 0;
      this.resize();
      this.button("touchFull").focus({preventScroll:true});
    }
    draw() {
      const w = this.canvas.width / this.cols, h = this.canvas.height / this.rows;
      for (let y = 0; y < this.rows; y++) for (let x = 0; x < this.cols; x++) {
        this.ctx.fillStyle = this.cells.has(y * this.cols + x) ? "#16834b" : "#e5e7eb";
        this.ctx.fillRect(x*w+1, y*h+1, w-2, h-2);
      }
      const count = `${this.cells.size}/${this.cols*this.rows}`;
      this.msg("touchCount", count + " ô đã nhận thao tác" + (this.preview ? " · Kết quả toàn màn hình. Bấm Thử lại để dùng khung nhỏ." : ""));
    }
    stopAll() { this.camera.stop(); this.clearRecording(); this.el("pitch").value = this.el("roll").value = 0; for (const cleanup of [...this.cleanups]) cleanup(); this.cleanups.clear(); }
    screenShow() {
      this.screen.hidden = false;
      this.screen.style.display = "block";
      this.screen.style.background = COLORS[this.colorIndex];
      this.screen.setAttribute("aria-label", `Màu ${this.colorIndex+1}/5. Chạm để tiếp tục. Giữ để thoát.`);
      if (!this.surface) this.enterSurface(this.screen);
    }
    screenHide() {
      if (this.surface !== this.screen) return;
      this.exitSurface();
      this.screen.hidden = true;
      this.screen.style.display = "none";
      this.button("screenStart").focus({preventScroll:true});
    }
    clearRecording() {
      const player = this.el("recording");
      player.pause();
      player.removeAttribute("src");
      player.hidden = true;
      if (this.recordingURL) URL.revokeObjectURL(this.recordingURL);
      this.recordingURL = null;
      this.el("wave").hidden = true;
    }
    async playTone() {
      if (this.button("play").disabled) return;
      this.el("recording").pause();
      const Audio = global.AudioContext || global.webkitAudioContext;
      this.set("speaker", null);
      this.button("speakerPass").disabled = this.button("speakerFail").disabled = true;
      let ctx, stopped = false;
      const timers = [];
      const cleanup = () => {
        if (stopped) return;
        stopped = true;
        timers.forEach(clearTimeout);
        ctx?.close().catch(()=>{});
        this.cleanups.delete(cleanup);
        this.button("play").disabled = this.button("mic").disabled = false;
      };
      this.cleanups.add(cleanup);
      this.button("play").disabled = this.button("mic").disabled = true;
      try {
        ctx = new Audio();
        timers.push(setTimeout(() => { cleanup(); this.msg("audioMsg","Âm thanh bị gián đoạn. Hãy thử lại."); }, 9000));
        await ctx.resume();
        if (stopped) return;
        [250, 1000, 4000].forEach((hz, i) => {
          const osc = ctx.createOscillator(), gain = ctx.createGain();
          const start = ctx.currentTime + i * 1.25 + .05;
          osc.frequency.value = hz;
          gain.gain.setValueAtTime(0, start);
          gain.gain.linearRampToValueAtTime(.065, start + .05);
          gain.gain.setValueAtTime(.065, start + .92);
          gain.gain.linearRampToValueAtTime(0, start + 1);
          osc.connect(gain).connect(ctx.destination);
          timers.push(setTimeout(() => this.msg("audioMsg", `Âm ${i+1}/3 · ${hz} Hz`), i*1250));
          if (i === 2) osc.onended = () => {
            if (stopped) return;
            cleanup();
            this.msg("audioMsg","Bạn nghe rõ cả 3 âm chứ? Nếu âm nhỏ hoặc rè, kiểm tra âm lượng và thử lại.");
            this.button("speakerPass").disabled = this.button("speakerFail").disabled = false;
          };
          osc.start(start); osc.stop(start+1);
        });
      } catch { cleanup(); this.msg("audioMsg","Không thể phát âm thử. Chưa thể kết luận."); }
    }
    async testMic() {
      if (this.button("mic").disabled) return;
      this.clearRecording();
      this.set("mic", null);
      this.button("micPass").disabled = this.button("micFail").disabled = true;
      if (!global.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        this.msg("micMsg","Cần HTTPS hoặc localhost để kiểm tra mic."); return;
      }
      const Audio = global.AudioContext || global.webkitAudioContext;
      let ctx, stream, recorder, timer, deadline, ended = false, peak = 0, frames = 0, voiced = 0;
      const chunks = [], wave = this.el("wave"), pen = wave.getContext("2d");
      this.button("mic").disabled = this.button("play").disabled = true;
      const cleanup = () => {
        if (ended) return;
        ended = true;
        clearInterval(timer); clearTimeout(deadline);
        if (recorder?.state === "recording") recorder.stop();
        stream?.getTracks().forEach(t=>t.stop());
        ctx?.close().catch(()=>{});
        this.cleanups.delete(cleanup);
        this.button("mic").disabled = this.button("play").disabled = false;
      };
      this.cleanups.add(cleanup);
      const finish = () => {
        if (ended) return;
        const interrupted = ctx.state !== "running" || frames < 20 || !stream.active;
        cleanup();
        if (interrupted) { this.msg("micMsg","Phép đo bị gián đoạn. Hãy thử lại."); return; }
        const enough = voiced >= 3;
        if (chunks.length) {
          const blob = new Blob(chunks, {type:chunks[0].type || recorder.mimeType});
          this.recordingURL = URL.createObjectURL(blob);
          const player = this.el("recording");
          player.src = this.recordingURL; player.hidden = false;
        }
        const level = peak ? Math.round(20*Math.log10(peak)) + " dBFS" : "im lặng";
        this.msg("micMsg", `RMS cao nhất ${level}. ` +
          (enough ? "Có tín hiệu. " : "Tín hiệu yếu, hãy nói gần mic và thử lại. ") +
          (chunks.length ? "Nghe lại trước khi xác nhận." : "Trình duyệt chỉ đo được mức âm, không có bản nghe lại."));
        this.button("micPass").disabled = !enough;
        this.button("micFail").disabled = false;
      };
      try {
        this.msg("micMsg","Cho phép mic rồi nói vài từ trong 5 giây.");
        deadline = setTimeout(()=>{ cleanup(); this.msg("micMsg","Quá thời gian chờ quyền mic. Thử lại."); },20000);
        ctx = new Audio(); await ctx.resume();
        if (ended) return;
        stream = await navigator.mediaDevices.getUserMedia({audio:true});
        if (ended) { stream.getTracks().forEach(t=>t.stop()); return; }
        clearTimeout(deadline);
        const analyser = ctx.createAnalyser(); analyser.fftSize = 1024;
        ctx.createMediaStreamSource(stream).connect(analyser);
        const samples = new Float32Array(analyser.fftSize);
        try {
          recorder = new MediaRecorder(stream);
          recorder.ondataavailable = e => { if (!ended && e.data.size) chunks.push(e.data); };
          recorder.onstop = () => { if (!ended && performance.now()-start >= 4900) finish(); };
          recorder.onerror = () => { chunks.length = 0; };
          recorder.start();
        } catch { recorder = null; }
        const start = performance.now();
        wave.hidden = false;
        timer = setInterval(()=>{
          analyser.getFloatTimeDomainData(samples);
          const rms = Math.sqrt(samples.reduce((sum,x)=>sum+x*x,0)/samples.length);
          peak = Math.max(peak,rms); frames++;
          if (rms >= .005) voiced++;
          pen.fillStyle="#103e35"; pen.fillRect(0,0,600,120);
          pen.strokeStyle="#76edba"; pen.lineWidth=2; pen.beginPath();
          for(let i=0;i<600;i++) pen.lineTo(i,60-58*Math.tanh(samples[i]*5));
          pen.stroke();
          const elapsed = performance.now()-start;
          this.msg("micMsg",`Đang đo · ${Math.max(0,Math.ceil(5-elapsed/1000))} giây · ${rms >= .005 ? "Có tín hiệu" : "Âm yếu"}`);
        },50);
        deadline = setTimeout(()=>{
          clearInterval(timer);
          if (recorder?.state === "recording") {
            recorder.stop();
            deadline = setTimeout(()=>{ chunks.length=0; finish(); },1000);
          } else finish();
        },5000);
      } catch (e) {
        if (!ended) {
          cleanup();
          this.msg("micMsg",e.name === "NotAllowedError" ? "Chưa cấp quyền mic. Cho phép rồi thử lại." : "Mic đang bận hoặc không khả dụng. Chưa thể kết luận.");
        }
      }
    }
    async testOrientation() {
      if (!global.isSecureContext || !global.DeviceOrientationEvent) { this.msg("orientationMsg", "Cần HTTPS và trình duyệt hỗ trợ cảm biến."); return; }
      this.set("orientation", null); this.button("orientation").disabled = true; this.button("orientationFail").disabled = true;
      const pitch=this.el("pitch"), roll=this.el("roll");
      pitch.value=roll.value=0;
      let first = null, timer, stopped = false, gotData = false;
      const receive = event => {
        if (!Number.isFinite(event.beta) || !Number.isFinite(event.gamma)) return;
        gotData = true; if (!first) { first = [event.beta, event.gamma]; return; }
        const delta = (a,b) => Math.abs(((a-b+540)%360)-180);
        pitch.value = Math.max(pitch.value,delta(event.beta,first[0]));
        roll.value = Math.max(roll.value,delta(event.gamma,first[1]));
        if (pitch.value >= 15 && roll.value >= 15) {
          cleanup(); this.set("orientation", true); this.msg("orientationMsg", "Đã nhận chuyển động trên cả hai trục. Không phải bài đo độ chính xác gyroscope.");
        }
      };
      const cleanup = () => { if (stopped) return; stopped = true; clearTimeout(timer); global.removeEventListener("deviceorientation", receive); this.cleanups.delete(cleanup); this.button("orientation").disabled = false; };
      this.cleanups.add(cleanup);
      try {
        if (typeof global.DeviceOrientationEvent.requestPermission === "function") {
          const permission = await global.DeviceOrientationEvent.requestPermission();
          if (stopped) return;
          if (permission !== "granted") { this.msg("orientationMsg", "Chưa được cấp quyền cảm biến."); cleanup(); return; }
        }
        global.addEventListener("deviceorientation", receive); this.msg("orientationMsg", "Nghiêng máy trái/phải và trước/sau trong 15 giây.");
        timer = setTimeout(() => { cleanup(); this.msg("orientationMsg", gotData ? "Có dữ liệu nhưng chưa thấy chuyển động đủ lớn. Thử lại." : "Không có dữ liệu; có thể do trình duyệt/quyền. Chưa thể kết luận."); this.button("orientationFail").disabled = !gotData; },15000);
      } catch { if (!stopped) { this.msg("orientationMsg", "Không thể truy cập cảm biến; chưa thể kết luận."); cleanup(); } }
    }
    testLocation() {
      if (!global.isSecureContext || !navigator.geolocation) { this.msg("locationMsg", "Cần HTTPS và quyền định vị."); return; }
      this.set("location", null); this.button("location").disabled = true; this.button("locationFail").disabled = true;
      let cancelled = false;
      const cleanup = () => { cancelled = true; this.cleanups.delete(cleanup); this.button("location").disabled = false; };
      this.cleanups.add(cleanup); this.msg("locationMsg", "Đang xin phép định vị. Không lưu hoặc gửi tọa độ.");
      navigator.geolocation.getCurrentPosition(pos => {
        if (cancelled) return;
        cleanup();
        const accuracy = pos.coords.accuracy;
        if (!Number.isFinite(accuracy) || accuracy < 0) { this.msg("locationMsg","Thiếu độ chính xác. Hãy đo lại."); return; }
        this.set("location", true);
        this.msg("locationMsg", `Đã nhận vị trí · Sai số ước tính ${Math.ceil(accuracy)} m. ` +
          (accuracy > 100 ? "Vị trí gần đúng, có thể thử lại ở nơi thoáng." : "Đã nhận phản hồi định vị."));
      }, error => {
        if (cancelled) return; cleanup(); this.msg("locationMsg", "Chưa nhận được vị trí. Kiểm tra quyền và thử lại ở nơi thoáng; không tự coi là lỗi.");
        this.button("locationFail").disabled = error.code !== 2;
      }, {enableHighAccuracy:true, timeout:15000, maximumAge:0});
    }
    action(name) {
      if (this.surface && !["nextColor","screenExit","reset","touchReset"].includes(name)) return;
      switch (name) {
        case "touchFull": this.openTouch(); break;
        case "touchReset": this.preview = false; this.cells.clear(); this.set("touch", null); this.draw(); break;
        case "touchFail": if (this.cells.size > 0 && this.cells.size < this.rows*this.cols) this.set("touch",false); else this.msg("touchCount","Thử vuốt tất cả ô trước khi xác nhận lỗi."); break;
        case "screenStart": this.colorIndex=0; this.set("deadPixel",null); this.button("screenPass").disabled=this.button("screenFail").disabled=true; this.screenShow(); break;
        case "nextColor": if (++this.colorIndex < COLORS.length) this.screenShow(); else { this.screenHide(); this.button("screenPass").disabled=this.button("screenFail").disabled=false; } break;
        case "screenExit": this.screenHide(); break;
        case "screenPass": this.set("deadPixel",false); break;
        case "screenFail": this.set("deadPixel",true); break;
        case "play": this.playTone(); break;
        case "speakerPass": this.set("speaker",true); break;
        case "speakerFail": this.set("speaker",false); break;
        case "mic": this.testMic(); break;
        case "micPass": this.set("mic",true); break;
        case "micFail": this.set("mic",false); break;
        case "orientation": this.testOrientation(); break;
        case "orientationFail": this.set("orientation",false); break;
        case "location": this.testLocation(); break;
        case "locationFail": this.set("location",false); break;
        case "reset": this.camera.reset(); this.closeTouch(); this.preview = false; this.stopAll(); this.state=newState(); this.cells.clear(); this.screenHide(); this.draw(); this.refresh();
          for (const name of ["screenPass","screenFail","speakerPass","speakerFail","micPass","micFail","orientationFail","locationFail"]) this.button(name).disabled=true;
          for (const name of ["audioMsg","micMsg","orientationMsg","locationMsg"]) this.msg(name, ""); break;
      }
    }
    destroy() {
      this.leaveTest();
      document.removeEventListener("fullscreenchange",this.onFullscreen);
      document.removeEventListener("keydown",this.onKey);
      this.disposed=true; this.stopAll(); this.camera.destroy(); this.root.removeEventListener("click",this.click); this.canvas.removeEventListener("pointerdown",this.onPointer); this.canvas.removeEventListener("pointermove",this.onPointer); global.removeEventListener("resize",this.resize); global.removeEventListener("pagehide",this.pagehide); this.root.replaceChildren(); }
  }
  const api = { CameraTest, analyseFrame, HardwareTest, buildClientInput, newState };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else global.ReTechHardware = api;
})(typeof window !== "undefined" ? window : globalThis);
