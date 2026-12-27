// UI collects measurements only. The API classifies the signals.
const waitMs = ms => new Promise(resolve => setTimeout(resolve, ms));
class AutoHardware {
  constructor(root, notify) {
    this.notify = notify;
    this.values = {};
    this.partial = false;
    this.jobs = new Map();
    const hw = this.hw = new ReTechHardware.HardwareTest(root, () => this.update());
    this.maxContacts=0;
    const sections = root.querySelectorAll('.rt-step');
    const multi=document.createElement("button");
    multi.type="button";
    multi.style.touchAction="none";
    multi.style.userSelect="none";
    multi.style.width="100%";
    multi.style.minHeight="72px";
    multi.textContent="Đa điểm · 0";
    multi.addEventListener("touchstart",e=>{
      e.preventDefault();
      this.maxContacts=Math.min(32,Math.max(this.maxContacts,e.targetTouches.length));
      multi.textContent="Đa điểm · "+this.maxContacts;
    },{passive:false});
    sections[0].append(multi);
    for (const index of [2,3]) sections[index].hidden = true;
    sections[2].insertAdjacentHTML('beforebegin', `
      <section class="rt-step"><h2>3. Loa và mic</h2>

      <button id="audio">Đo âm thanh</button><p role="status"></p></section>
      <section class="rt-step"><h2>4. Chuyển động và định vị</h2>

      <button id="motion">Đo độ nghiêng</button><p role="status"></p>
      <button id="location">Đo độ chính xác vị trí</button><p role="status"></p></section>`);
    for (const key of ['audio','motion','location']) {
      const button = root.querySelector('#'+key);
      button.onclick = () => this.run(key, button);
    }
    const partial = hw.button('touchFail');
    partial.textContent = 'Ghi nhận chưa phủ đủ';
    const unsure = document.createElement('button');
    unsure.textContent = 'Chưa chắc';
    unsure.disabled = true;
    sections[1].append(unsure);
    unsure.onclick = () => {
      this.values.display = 'uncertain';
      hw.set('deadPixel',null);
      sections[1].querySelector('small').textContent = 'Cần xem lại';
    };
    const action = hw.action.bind(hw);
    hw.action = name => {
      if (name === 'reset') {
        this.cancel(); this.maxContacts=0; multi.textContent="Đa điểm · 0";
        this.values = {};
        for (const p of root.querySelectorAll('.rt-step > p[role=status]')) p.textContent = '';
      }
      if (['touchReset','reset'].includes(name)) this.partial = false;
      if (['screenStart','reset'].includes(name)) delete this.values.display;
      if (name === 'touchFail') this.partial = true;
      else action(name);
      if (name === 'screenPass') this.values.display = 'clear';
      if (name === 'screenFail') this.values.display = 'issue';
      unsure.disabled = hw.button('screenPass').disabled;
      this.update();
    };
    for (const type of ['pointerdown','pointermove']) hw.canvas.addEventListener(type,()=>this.update());
    this.setupCamera(hw.camera);
    this.hide = () => { if (document.hidden) this.cancel(); };
    document.addEventListener('visibilitychange',this.hide);
    this.update();
  }
  update() {
    if (!this.hw || this.hw.disposed) return;
    const n = this.hw.cells.size;
    this.hw.button('touchFail').disabled = !n || n===60;
    const count = Object.keys(this.values).length + Number(n===60 || (n>0 && this.partial));
    this.notify(count, count===7 && !this.jobs.size && !this.hw.camera.side);
  }
  report(phone_model) {
    const platform_hint=/android/i.test(navigator.userAgent)?"Android":/iphone|ipad/i.test(navigator.userAgent)?"iOS":"other";
    const age=document.getElementById("deviceAge").value;
    return {...this.values,platform_hint,max_contacts:this.maxContacts,age_months:age===""?null:Number(age),phone_model, touch:[...this.hw.cells], colors:5};
  }
  cancel() {
    for (const job of [...this.jobs.values()]) job.finish('interrupted');
    this.hw.camera.stop();
    this.update();
  }
  destroy() {
    document.removeEventListener('visibilitychange',this.hide);
    this.cancel();
    this.hw.destroy();
  }
  run(key, button) {
    if (this.jobs.has(key)) return;
    delete this.values[key];
    const msg = button.nextElementSibling;
    button.disabled = true;
    msg.textContent = 'Đang chờ quyền truy cập…';
    const job = {
      cleanup:()=>{},
      active:()=>this.jobs.get(key)===job,
      finish:(value, text)=>{
        if (!job.active()) return;
        this.jobs.delete(key);
        clearTimeout(job.timer);
        job.cleanup();
        button.disabled = false;
        msg.textContent = text || ({denied:'Chưa cấp quyền.',unsupported:'Cần HTTPS và thiết bị hỗ trợ.',
          timeout:'Hết thời gian đo.',interrupted:'Phép đo bị gián đoạn.'}[value]+' Cần kiểm tra lại.');
        this.values[key] = value;
        this.update();
      },
      show:text=>{if(job.active()) msg.textContent=text;}
    };
    this.jobs.set(key,job);
    this.update();
    job.timer = setTimeout(()=>job.finish('timeout'),20000);
    if (!window.isSecureContext) return job.finish('unsupported');
    this[key](job).catch(e=>job.finish(e.name==='NotAllowedError'?'denied':'interrupted'));
  }
  async audio(job) {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context || !navigator.mediaDevices?.getUserMedia) return job.finish('unsupported');
    const ctx = new Context();
    let stream;
    job.cleanup = () => {stream?.getTracks().forEach(t=>t.stop());ctx.close().catch(()=>{});};
    await ctx.resume();
    if (!job.active()) return;
    stream = await navigator.mediaDevices.getUserMedia({audio:{
      echoCancellation:false,noiseSuppression:false,autoGainControl:false}});
    if (!job.active()) return stream.getTracks().forEach(t=>t.stop());
    const analyser = ctx.createAnalyser();
    analyser.fftSize=2048;
    analyser.smoothingTimeConstant=0;
    const source = ctx.createMediaStreamSource(stream);
    source.connect(analyser);
    const spectrum=new Float32Array(analyser.frequencyBinCount);
    const wave=new Float32Array(analyser.fftSize);
    let active=0, clipped=0, frames=0;
    const frequencies=[500,1000,2000], tones=[], spread_db=[], harmonic_db=[];
    const band=hz=>{
      const i=Math.round(hz*wave.length/ctx.sampleRate);
      return Math.max(-140,...spectrum.slice(i-2,i+3));
    };
    job.show('Đang đo tiếng nền…');
    await waitMs(350);
    const noise=frequencies.map(()=>-140);
    for (let i=0;i<10;i++) {
      await waitMs(55);
      if (!job.active()) return;
      analyser.getFloatFrequencyData(spectrum);
      frequencies.forEach((hz,k)=>noise[k]=Math.max(noise[k],band(hz)));
    }
    for (const [k,hz] of frequencies.entries()) {
      job.show('Đang đo âm '+(k+1)+'/3…');
      const osc=ctx.createOscillator(), gain=ctx.createGain(), now=ctx.currentTime;
      osc.frequency.value=hz;
      gain.gain.setValueAtTime(0,now);
      gain.gain.linearRampToValueAtTime(.08,now+.04);
      gain.gain.setValueAtTime(.08,now+.54);
      gain.gain.linearRampToValueAtTime(0,now+.59);
      osc.connect(gain).connect(ctx.destination);
      osc.start(); osc.stop(now+.6);
      const levels=[], harmonics=[];
      for(let i=0;i<11;i++){
        await waitMs(55);
        if (!job.active()) return;
        analyser.getFloatFrequencyData(spectrum);
        levels.push(band(hz)); harmonics.push(band(2*hz)-band(hz));
        analyser.getFloatTimeDomainData(wave);
        let power=0;
        for (const x of wave) {power+=x*x;if(Math.abs(x)>=.99) clipped++;}
        frames++;
        if(Math.sqrt(power/wave.length)>.003) active++;
      }
      const sorted=levels.slice().sort((a,b)=>a-b);
      spread_db.push(Math.round(sorted[8]-sorted[2]));
      harmonic_db.push(Math.round(harmonics.sort((a,b)=>a-b)[5]));
      tones.push(Math.round(levels.sort((a,b)=>a-b)[5]-noise[k]));
    }
    if (stream.getAudioTracks()[0].readyState!=='live') return job.finish('interrupted');
    job.finish({spread_db,harmonic_db,active:active/frames,clipped:clipped/(frames*wave.length),tones},
      'Mức tăng so với nền · '+tones.join(' / ')+' dB. Mic có tín hiệu ở '+Math.round(active*100/frames)+'% số mẫu.');
  }
  async motion(job) {
    const Orientation=window.DeviceOrientationEvent;
    if (!Orientation) return job.finish('unsupported');
    if (Orientation.requestPermission && await Orientation.requestPermission()!=='granted') return job.finish('denied');
    if (!job.active()) return;
    job.show('Nghiêng máy theo hai hướng…');
    const m={pitch:0,roll:0,samples:0};
    let first,previous;
    const onMove=({beta,gamma})=>{
      if (!Number.isFinite(beta)||!Number.isFinite(gamma)) return;
      first ??= [beta,gamma];
      const delta=Math.abs(beta-first[0]);
      m.pitch=Math.max(m.pitch,Math.min(delta,360-delta));
      m.roll=Math.max(m.roll,Math.abs(gamma-first[1]));
      const tick=performance.now();
      if(previous!==undefined)m.gap_ms=Math.max(m.gap_ms||0,Math.round(tick-previous));
      previous=tick;
      m.samples++;
      const text='Dọc '+Math.round(m.pitch)+'° · Ngang '+Math.round(m.roll)+'°';
      job.show(text);
      if(m.samples>=3 && Math.min(m.pitch,m.roll)>=15) job.finish(m,text);
    };
    window.addEventListener('deviceorientation',onMove);
    job.cleanup=()=>window.removeEventListener('deviceorientation',onMove);
  }
  async location(job) {
    const geo=navigator.geolocation;
    if (!geo) return job.finish('unsupported');
    const readings=[];
    let timer;
    job.cleanup=()=>clearTimeout(timer);
    const read=()=>geo.getCurrentPosition(p=>{
      if (!job.active()) return;
      readings.push(p.coords.accuracy);
      const text='Sai số ước tính · '+readings.map(Math.round).join(' / ')+' m';
      if (readings.length===2) job.finish(readings,text);
      else {job.show(text+' · Đang đo lần hai…');timer=setTimeout(read,1100);}
    },e=>job.finish(e.code===1?'denied':'timeout'),{enableHighAccuracy:true,maximumAge:0,timeout:9000});
    read();
  }
  setupCamera(cam) {
    const u=cam.ui;
    const key=side=>side==='user'?'front':'rear';
    cam.root.querySelector('h2').textContent='5. Camera trước và sau';

    u.snap.textContent='Đo 3 khung hình';
    cam.update=()=>{
      u.results.textContent=['environment','user'].map(side=>{
        const v=this.values[key(side)];
        return cam.labels[side]+' · '+(!v?'Chưa đo':Array.isArray(v)?'Đã lấy 3 mẫu':'Cần thử lại');
      }).join('  /  ');
      this.update();
    };
    const stop=cam.stop.bind(cam);
    cam.stop=msg=>{
      const side=cam.side;
      if (side && !this.values[key(side)]) this.values[key(side)]='interrupted';
      stop(msg);
      u.snap.disabled=false;
      cam.update();
    };
    for (const side of Object.keys(cam.labels)) u[side].onclick=()=>{
      cam.stop();
      delete this.values[key(side)];
      cam.start(side);
    };
    u.snap.onclick=async()=>{
      if (!cam.track || u.snap.disabled) return;
      const version=cam.version, frames=[], v=u.live;
      const canvas=document.createElement('canvas');
      canvas.width=canvas.height=240;
      const ctx=canvas.getContext('2d',{willReadFrequently:true});
      u.snap.disabled=true;
      try {
        for(let i=0;i<3;i++){
          await waitMs(280);
          if (version!==cam.version) return;
          const n=Math.min(v.videoWidth,v.videoHeight);
          if (!n || v.readyState<2 || cam.track.muted) throw Error();
          ctx.drawImage(v,(v.videoWidth-n)/2,(v.videoHeight-n)/2,n,n,0,0,240,240);
          const {brightness,detail}=ReTechHardware.analyseFrame(ctx.getImageData(0,0,240,240));
          frames.push({brightness,detail});
        }
        const mode=cam.track.getSettings?.()?.focusMode;
        if(["continuous","single-shot","manual","none"].includes(mode))frames[0].focus_mode=mode;
        this.values[key(cam.side)]=frames;
        cam.ids[cam.side]=cam.currentId;
        cam.stop((cam.track.getSettings?.()?.focusMode||"Không rõ chế độ nét")+" · Độ sáng "+frames.map(f=>f.brightness).join('/')+' · Chi tiết '+frames.map(f=>f.detail).join('/'));
      } catch { cam.stop('Không đọc được khung hình. Thử lại.'); }
    };
    cam.update();
  }
}
