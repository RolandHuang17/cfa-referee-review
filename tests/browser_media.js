async (page) => {
  const base = new URL(page.url()).origin;
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const errors = [];
  const onError = e => errors.push(String(e));
  const blockExternal = route => route.abort();
  const external = /^https:\/\//;
  const clips = /\/videos\/\d{4}\/.*\.mp4$/;
  const media = page.locator('#dvid');
  const requests = [];
  page.on('pageerror', onError);
  await page.route(external, blockExternal);
  const response = await page.request.head(base + '/videos/2025/i26c02-1.mp4');
  const local = response.ok();
  await response.dispose();
  try {
    await page.goto(base + '/index.html');
    await page.evaluate(() => localStorage.clear());
    if (!local) {
      // 在没有视频的 CI 检出中录制一段纯色测试帧。录制结果只保存在内存。
      const data = await page.evaluate(async () => {
        const canvas = document.createElement('canvas');
        canvas.width = 160;
        canvas.height = 90;
        const context = canvas.getContext('2d');
        const stream = canvas.captureStream(15);
        const rec = new MediaRecorder(stream, {mimeType:'video/webm;codecs=vp8'});
        const chunks = [];
        rec.ondataavailable = e => chunks.push(e.data);
        const done = new Promise(resolve => rec.onstop = resolve);
        rec.start();
        for (let i=0; i<25; i++) {
          context.fillStyle = i%2 ? '#254440' : '#244440';
          context.fillRect(0, 0, canvas.width, canvas.height);
          await new Promise(resolve => setTimeout(resolve, 80));
        }
        rec.stop();
        await done;
        stream.getTracks().forEach(track => track.stop());
        return [...new Uint8Array(await new Blob(chunks).arrayBuffer())];
      });
      check(data.length>300, '无法生成浏览器测试帧');
      await page.route(clips, route => {
        requests.push(new URL(route.request().url()).pathname);
        const range = route.request().headers().range;
        const start = range ? Number(range.slice(6).split('-')[0]) : 0;
        const headers = {'Accept-Ranges':'bytes'};
        if (range) headers['Content-Range'] = 'bytes '+start+'-'+(data.length-1)+'/'+data.length;
        return route.fulfill({status:range ? 206 : 200, headers, contentType:'video/webm',body:Buffer.from(data.slice(start))});
      });
    }
    await page.goto(base + '/season-2025.html#case-183');
    check(await page.locator('video').count() === 1,'判例页播放器不唯一');
    await media.evaluate(async v => {
      v.muted = true;
      await v.play();
    });
    await page.waitForFunction(() => {
      const v=document.getElementById('dvid');
      return v.currentTime > 0.2 && v.videoWidth > 0;
    }, null, {timeout:5000});
    await media.evaluate(v => { v.pause(); v.currentTime = 1.1; });
    await page.waitForFunction(() => {
      const v=document.getElementById('dvid');
      return !v.seeking && v.currentTime >= 1 && v.readyState >= 2;
    }, null, {timeout:5000});
    await page.locator('#noteBox').fill('观察点');
    await page.locator('#btnNoteTime').click();
    await page.locator('#noteView .ntime[data-sec="1"]').waitFor({timeout:3000});
    check((await page.locator('#noteBox').inputValue()).includes('[00:01]'), '时间标记错误');
    await media.evaluate(v => { v.currentTime = 0; });
    await page.locator('#noteView .ntime').click();
    await page.waitForFunction(() => {
      const v = document.getElementById('dvid');
      return v.currentTime >= 1 && !v.paused;
    },null,{timeout:3000});
    await media.evaluate(v => v.pause());
    const shot = await page.evaluate(() => {
      let png = false;
      const save = HTMLAnchorElement.prototype.click;
      try {
        HTMLAnchorElement.prototype.click = function () {
          png = this.href.startsWith('data:image/png;base64,') && this.download.endsWith('.png');
        };
        document.getElementById('btnShot').click();
      } finally { HTMLAnchorElement.prototype.click=save; }
      return png;
    });
    check(shot, '无法从当前视频帧导出截图');
    await page.locator('.vsw[data-i="1"]').click();
    await page.waitForFunction(() => {
      const v=document.getElementById('dvid');
      return v.currentSrc.endsWith('/2025/i26c02-2.mp4') && v.readyState>=1;
    }, null, {timeout:5000});
    if (!local) check(requests.some(s=>s.endsWith('i26c02-1.mp4')) && requests.some(s=>s.endsWith('i26c02-2.mp4')), '多角度资源路径错误');
    check(errors.length===0,errors.join(', '));
    return 'PASS 播放/拖动/时间戳/截图/多角度 ' + (local ? '本地视频' : '内存测试帧');
  } finally {
    await page.unroute(clips);
    await page.unroute(external,blockExternal);
    page.off('pageerror',onError);
  }
}
