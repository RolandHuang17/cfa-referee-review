async (page) => {
  const base = 'http://127.0.0.1:8765';
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const errors = [], remote = [];
  const onError = e => errors.push(String(e));
  const intercept = async route => {
    const request = route.request();
    remote.push([request.url(), request.headers().referer || '']);
    await route.abort();
  };
  const go = path => page.goto(base + '/' + path, {waitUntil: 'domcontentloaded'});
  const click = selector => page.locator(selector).first().click({timeout: 4000});
  const visible = selector => page.locator(selector).first().isVisible();
  const external = /^https:\/\//;
  page.on('pageerror', onError);
  await page.route(external, intercept);
  try {
    await page.setViewportSize({width:1440, height:950});
    await go('index.html');
    await page.evaluate(() => localStorage.clear());
    await page.reload();
    check(await page.locator('.grp-btn').count() === 3, '顶栏缺导航分组');
    await click('.grp-btn');
    check(await visible('.navpop'), '导航未展开');
    await page.keyboard.press('Escape');
    check(!await visible('.navpop'), '导航未关闭');
    await click('#btnTheme');
    const theme = await page.evaluate(() => localStorage.getItem('cfa.theme'));
    await click('#modeLite');
    await go('season-2026.html#case-183');
    check(await page.evaluate(t => t && document.documentElement.dataset.theme === t,theme), '跨页主题未保留');
    check(await visible('#srcActions') && !await visible('#dvid'), '轻量版仍加载视频界面');
    check(await page.locator('.prow.sel').getAttribute('data-seq') === '183', '判例锚点失效');
    const link = page.locator('#srcActions a[href*="videooss.thecfa.cn"]').first();
    check(await link.getAttribute('referrerpolicy') === 'no-referrer' &&
      (await link.getAttribute('rel')).split(' ').includes('noreferrer'), '直链缺少来源保护');
    await click('#btnHideAns');
    await click('#ansRevealBtn');
    check(!await visible('#ansGate'), '判例无法揭示');
    await page.keyboard.press('ArrowDown');
    check(await visible('#ansGate'), '切题后提前显示判定');
    await click('#favBtn');
    await page.reload();
    check(await visible('#ansGate') && await page.locator('#favBtn').getAttribute('aria-pressed') === 'true','收藏或隐藏模式未持久化');
    await click('#btnHideAns');
    await go('season-2026.html#cat-handball');
    await click('[data-v=wrong]');
    check(await page.evaluate(() => {
      const rows = [...document.querySelectorAll('.prow')];
      return rows.length > 0 && rows.every(el => {
        const c = bySeq[el.dataset.seq];
        return c.category === 'handball' && c.v === 'wrong';
      });
    }), '类别深链和判定筛选没有叠加');
    await go('season-2026.html#case-194');
    check(await page.locator('#srcActions a').count() === 1, '无视频判例不应出现视频链接');
    await go('scale.html#s2025-0-2');
    check(!await visible('.hvideo') && await visible('.lb-item.on[data-season="2025"] a'), '尺度轻量版年份错位');
    await go('season-2025.html#case-183');
    check(!remote.length, '轻量模式请求了站外资源');
    await click('#btnLite');
    await page.locator('#vfailGoLite').waitFor({timeout:6000});
    check(remote.length > 0 && remote.every(([u,r]) => new URL(u).host === 'videooss.thecfa.cn' && !r),
      '回退地址或 Referer 异常 ' + JSON.stringify(remote));
    await page.keyboard.press(']');
    check(await page.evaluate(() => localStorage.getItem('cfa.rate') === '1.25'), '视频倍速没有保存');
    await page.keyboard.press('r');
    check(await page.locator('#dvid').evaluate(v=>v.loop), '循环切换失败');
    await click('#btnPresent');
    check(await page.locator('video').count() === 1 && await visible('.present video'), '放映没有复用播放器');
    await page.keyboard.press('Escape');
    check(await visible('#detail #dvid'), '放映结束未归还播放器');
    await click('#btnLite');
    for (const [name, key, selector] of [['ifab','ifabEn','#btnEn'],['uefa','uefaEn','#btnEn'],['rfef','rfefEs','#btnEs']]) {
      await go(name + '.html');
      await click(selector);
      await page.reload();
      check(await page.evaluate(k => k in document.documentElement.dataset,key), name + ' 原文开关未保存');
      if (name === 'rfef') {
        check(!await visible('video') && await visible('.lite-banner'), '西班牙手册轻量版有误');
        await page.locator('#fFilter').fill('MD.1');
        check(await visible('[id="r-MD.1"]'), '西班牙手册无法按判例编号检索');
      }
    }
    for (const name of ['pro','weekly','conmebol','hns']) {
      await go(name + '.html');
      const count = () => page.locator('[data-search]:visible').count();
      const all = await count();
      await click('[data-chips] [data-f]:not([data-f="all"])');
      const filtered = await count();
      check(filtered > 0 && filtered < all, name + ' 筛选无效');
      await page.keyboard.press('/');
      check(await page.evaluate(() => document.activeElement.id === 'q'), name + ' 搜索快捷键无效');
      await page.locator('#q').fill('no-such-entry-测试-9999');
      check(await count() === 0, name + ' 空结果未清空');
      await page.locator('#q').fill('');
      check(await count() === filtered, name + ' 清空搜索时丢失筛选');
    }
    await go('search.html');
    await click('[data-g="intl"]');
    for (const word of ['Guidelines','实操指南']) {
      await page.locator('#q').fill(word);
      await page.locator('#sres a[href="ifab.html#guidelines-introduction"]').first().waitFor({timeout:4000});
    }
    await click('#sres a[href="ifab.html#guidelines-introduction"]');
    check(await visible('#guidelines-introduction'), '搜索没有到达 IFAB 配套页');
    await go('quiz.html');
    const independent = await page.evaluate(() => {
      const three = DATA.bank.filter(q=>q.t==='scale' && q.s==='2025' && q.id==='1');
      const keys = three.map(q=>q.k);
      if (new Set(keys).size!==3 || BANK['sc-2025-1']?.series!=='var') return false;
      const [first,second] = three;
      recordWrong(first, '错选', null);
      recordStat(first.k,false);
      const stored = JSON.parse(localStorage.getItem('cfa.quiz.wrong'));
      const stats = JSON.parse(localStorage.getItem('cfa.quiz.stats'));
      return Object.keys(BANK).length===DATA.bank.length && stored[first.k]?.wrong===1 &&
        stats[first.k]?.w===1 && !stored[second.k] && !stats[second.k] &&
        new Set(three.map(qLink)).size===3;
    });
    check(independent, '同号尺度场景共用了错题或复习记录');
    const faq = await page.evaluate(() => {
      const q=DATA.bank.find(v => v.t === 'var');
      sel.mode='practice'; sel.count=1; sel.timer='off';
      startRound([q]);
      return [q.k,q.ans,q.link];
    });
    check(await page.locator('#qForm .opt').count() === 4, 'VAR 选项数量有误');
    await page.locator('#qForm .opt').nth((faq[1]+1)%4).click();
    await click('#btnSubmit');
    check(await page.evaluate(k => wrong[k]?.stage === 0 && dueCount() > 0,faq[0]),'答错后未安排复习');
    await page.evaluate(k => startRound([BANK[k]]),faq[0]);
    await page.locator('#qForm .opt').nth(faq[1]).click();
    await click('#btnSubmit');
    check(await page.evaluate(k=>wrong[k]?.stage===1 && wrong[k].due>Date.now(),faq[0]),'复习答对没有晋级');
    const tsv = await page.evaluate(async () => {
      const create=URL.createObjectURL.bind(URL);
      let output;
      URL.createObjectURL = blob => {output=blob; return create(blob);};
      document.getElementById('btnAnki').click();
      URL.createObjectURL=create;
      return output.text();
    });
    check(tsv.startsWith('#separator:tab\n#html:true\n') && tsv.includes(faq[2]) &&
      tsv.trim().split('\n').slice(2).every(line => line.split('\t').length === 3), 'Anki TSV 文件头、列或来源有误');
    for (const year of ['2024','2025','2026']) {
      await go('stats-' + year + '.html');
      await click('#btnBenefit');
      await click('.lg-chip[data-lg="足协杯"]');
      await click('.lg-chip[data-lg=""]');
      const head = page.locator('.teamcard .thead').first();
      await head.focus();
      await page.keyboard.press('Enter');
      check(await visible('.teamcard.open .detail a[href^="season-' + year + '.html#case-"]'), year + ' 球队明细键盘或链接失效');
      check(await page.locator('svg title').count() > 2, '趋势图缺少提示');
    }
    await page.setViewportSize({width:390,height:844});
    for (const name of ['index','search','season-2026','stats-2026','scale','quiz','rules','weekly','hns','rfef','ifab','rap','intl']) {
      await go(name+'.html');
      const widths = await page.evaluate(() => [document.documentElement.scrollWidth,innerWidth]);
      check(widths[0]<=widths[1], name + ' 窄屏溢出 ' + widths);
    }
    await click('#btnNav');
    check(await visible('#navDrawer'), '手机导航无法打开');
    await page.keyboard.press('Escape');
    check(!await visible('#navDrawer'), '手机导航无法关闭');
    await page.emulateMedia({media:'print'});
    for (const name of ['season-2026','stats-2026','rules']) {
      await go(name+'.html');
      check(!await visible('.topbar') && !await visible('video'), name + ' 打印时显示顶栏或视频');
    }
    check(!errors.length, '页面异常 ' + errors.join(', '));
    return 'PASS 导航/轻量与视频回退/判例复盘/国际筛选/译制搜索/VAR间隔复习/Anki/统计/窄屏/打印';
  } finally {
    await page.emulateMedia({media:null});
    await page.setViewportSize({width:1440,height:950});
    await page.unroute(external,intercept);
    page.off('pageerror',onError);
  }
}
