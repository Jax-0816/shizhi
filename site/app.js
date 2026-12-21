'use strict';
const $ = (selector) => document.querySelector(selector);
const issue = JSON.parse($('#issue').textContent);
const key = 'shizhi:' + location.pathname + ':v1';
const dialog = $('dialog');
const drafts = new Map();
let favorites = new Map();
let current,
  savedOnly = false,
  category = '全部';
try {
  favorites = new Map(JSON.parse(localStorage.getItem(key) || '[]'));
} catch {
  /* Browsers can block storage on file URLs. */
}

const icon = (name) => '<svg aria-hidden="true"><use href="#' + name + '"/></svg>';
const escapeText = (value) =>
  String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
const tag = (item) =>
  `<span class="category" data-cat="${escapeText(item.category)}">${escapeText(item.category)}</span>`;
const byline = (item) =>
  escapeText(item.source) + '<span>' + (item.date.slice(5).replace('-', '/') || '常青') + '</span>';
const openBtn = (item) => `<button class="open">${escapeText(item.title)}</button>`;
const saveBtn = (item) =>
  `<button class="save" aria-pressed="${favorites.has(item.url)}" aria-label="收藏 ${escapeText(item.title)}">${icon('bookmark')}</button>`;

function card(item, i) {
  const image = { 科学趣闻: 'science', 生活妙招: 'life' }[item.category] || 'ai';
  return `<article data-index="${i}">
    <svg class="cover" viewBox="0 0 400 174" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><use href="#${image}"/></svg>
    <span class="rank">TOP 0${i + 1}</span>
    <div class="info"><div class="meta">${tag(item)} · ${escapeText(item.source)}</div>
    ${openBtn(item)}<p>${escapeText(item.why)}</p></div>${saveBtn(item)}</article>`;
}

function entries() {
  return savedOnly ? Array.from(favorites.values()).reverse() : issue.items;
}

function render() {
  const list = entries();
  const query = $('input').value.trim().toLowerCase();
  $('#saved').setAttribute('aria-pressed', savedOnly);
  $('#saved b').textContent = favorites.size;
  $('#list-title').textContent = savedOnly ? '我的收藏' : '全部选题';
  $('#featured').hidden = savedOnly || !!query || category !== '全部';
  $('#picks').innerHTML = issue.items.slice(0, 3).map(card).join('');
  const categories = ['全部', ...new Set(list.map((x) => x.category))];
  if (!categories.includes(category)) category = '全部';
  $('nav').innerHTML = categories
    .map((c) => `<button aria-pressed="${category === c}">${escapeText(c)}</button>`)
    .join('');
  const rows = list.map((item, i) => {
    if (category !== '全部' && category !== item.category) return '';
    if (!(item.title + item.source + item.category).toLowerCase().includes(query)) return '';
    return `<div class="row" data-index="${i}">${tag(item)}${openBtn(item)}
      <span class="byline">${byline(item)}</span>${saveBtn(item)}</div>`;
  });
  const empty =
    savedOnly && !list.length
      ? '点选题旁的书签，在此浏览本机收藏。'
      : '没有匹配的选题，换个关键词或分类试试。';
  $('#rows').innerHTML = rows.join('') || `<p class="empty">${empty}</p>`;
}

function updateStar() {
  const on = favorites.has(current.url);
  $('#star').setAttribute('aria-pressed', on);
  $('#star').innerHTML = icon('bookmark') + (on ? '已收藏' : '收藏');
}

function toggle(item) {
  if (favorites.has(item.url)) favorites.delete(item.url);
  else favorites.set(item.url, item);
  try {
    localStorage.setItem(key, JSON.stringify([...favorites]));
  } catch {
    $('footer').textContent = '浏览器未允许本地存储，收藏仅在本次打开时有效。';
  }
  render();
  if (dialog.open) updateStar();
}

function detail(item) {
  current = item;
  $('#tag').innerHTML = tag(item) + ' · ' + escapeText(item.kind);
  $('#detail-title').textContent = item.title;
  $('#source').href = /^https:\/\//.test(item.url) ? item.url : '#';
  $('#source').innerHTML =
    escapeText(item.source) + (item.date ? ' · ' + item.date : '') + ' · 查看原文 ' + icon('arrow');
  for (const field of ['fact', 'why', 'angle']) $('#' + field).textContent = item[field];
  $('#fact').hidden = !item.fact;
  $('#write').textContent = drafts.has(item.url) ? '查看口播草稿' : '生成口播草稿';
  $('#draft').hidden = true;
  $('#copy').textContent = '复制文案';
  updateStar();
  dialog.showModal();
  dialog.scrollTop = 0;
}

function scriptFor(item) {
  if (item.script) return item.script;
  if (!item.date)
    return (
      item.title +
      '\n\n' +
      item.fact +
      '\n\n' +
      (item.category === '科学趣闻' ? '下次碰到这个问题，你会怎么跟朋友解释？' : '你平时是怎么做的？')
    );
  const hook = {
    'AI 前沿': '这次的 AI 新进展，和我们到底有什么关系？',
    数字生活: '这个变化，值得你现在就试吗？',
    科学趣闻: '先猜一下，这个发现最让人意外的地方在哪里？',
    新鲜事: '今天分享一件我刚看到的新鲜事。',
  }[item.category];
  const attribution = item.kind === '媒体线索' ? '报道' : '发布的消息';
  const context =
    item.fact && /[一-龥]/.test(item.fact) && !item.fact.includes(item.title) ? '\n' + item.fact : '';
  const date = item.date.slice(5).replace('-', '月') + '日';
  return (
    hook +
    '\n\n根据' +
    item.source +
    '在' +
    date +
    attribution +
    '，' +
    item.title.replace(/[。，！？]$/, '') +
    '。' +
    context +
    '\n\n' +
    (item.category === 'AI 前沿'
      ? '要判断它有没有用，我会看两点，自己能不能用上，做同一件事能不能少花时间。你最想拿它试什么？'
      : '如果只能追问一个细节，你最想知道什么？我会挑一个问题，下一期接着讲。')
  );
}

$('#saved').onclick = () => {
  savedOnly = !savedOnly;
  $('input').value = '';
  category = '全部';
  render();
};
$('nav').onclick = (event) => {
  if (!event.target.matches('button')) return;
  category = event.target.textContent;
  render();
};
$('input').oninput = render;
$('main').onclick = (event) => {
  const target = event.target.closest('[data-index]');
  if (!target) return;
  const item = entries()[target.dataset.index];
  if (event.target.closest('.save')) toggle(item);
  else detail(item);
};
$('#closeBtn').onclick = () => dialog.close();
dialog.onclick = (e) => {
  const box = dialog.getBoundingClientRect();
  if (
    e.target === dialog &&
    (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
  )
    dialog.close();
};
$('#star').onclick = () => toggle(current);
$('#write').onclick = () => {
  const area = $('textarea');
  area.value = drafts.get(current.url) ?? scriptFor(current);
  drafts.set(current.url, area.value);
  $('#write').textContent = '查看口播草稿';
  $('#draft').hidden = false;
  dialog.scrollTop = dialog.scrollHeight;
};
$('textarea').oninput = (e) => {
  drafts.set(current.url, e.target.value);
  $('#copy').textContent = '复制文案';
};
$('#copy').onclick = async () => {
  const area = $('textarea');
  try {
    await navigator.clipboard.writeText(area.value);
  } catch {
    area.select();
    if (!document.execCommand('copy')) {
      $('#copy').textContent = '请手动复制';
      return;
    }
  }
  $('#copy').textContent = '已复制';
};
const [date, time] = issue.updated.split(' ');
const weekday = '日一二三四五六'[new Date(date + 'T12:00:00').getDay()];
$('#today').textContent = date.replaceAll('-', '.') + '  周' + weekday;
$('footer').textContent =
  '本期 ' +
  issue.items.length +
  ' 条 · 北京时间 ' +
  time +
  ' 更新 · 收藏仅存本机' +
  (issue.missing.length ? ' · 暂未连上 ' + issue.missing.join('、') : '');
render();
