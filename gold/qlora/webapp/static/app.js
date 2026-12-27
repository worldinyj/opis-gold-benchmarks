"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const ACT = {confirm: "확정", modify: "수정", drop: "드랍", add: "추가", clear: "검토 취소"};
const ROLE = {admin: "관리자", reviewer: "검토자", viewer: "열람자"}, LEVEL = {admin: 3, reviewer: 2, viewer: 1};
const RUN = {queued: "대기", running: "분석 중", done: "분석 완료", error: "오류", cancelled: "취소됨"};
let me = null, current = null, viewRun = null, state = null, openForm = null, models = [], tab = "review", caseLimit = 50;
const expanded = new Set();
const can = role => me && LEVEL[me.role] >= LEVEL[role];

// ---------------------------------------------------------------- 공통
async function api(path, body, opt = {}) {
  const o = {...opt, headers: {}};
  if (body !== undefined) {
    o.method = "POST";
    if (body instanceof FormData) o.body = body;
    else { o.body = JSON.stringify(body); o.headers["Content-Type"] = "application/json"; }
    if (me) o.headers["X-CSRF-Token"] = me.csrf;
  }
  let r;
  try { r = await fetch(path, o); } catch { throw new Error("서버에 연결하지 못했습니다. 잠시 뒤 다시 시도하세요."); }
  if (!r.ok) {
    let m = `요청이 실패했습니다(${r.status})`;
    try { const d = (await r.json()).detail; if (typeof d === "string") m = d; else if (Array.isArray(d)) m = "입력한 값이 형식에 맞지 않습니다."; } catch { /* 본문 없음 */ }
    if (r.status === 401 && path !== "/api/login") showLogin(me ? "로그인 시간이 끝났습니다. 다시 로그인하세요." : "");
    const e = new Error(m); e.status = r.status; throw e;
  }
  return r.json();
}
let toastTimer;
function toast(msg, bad) {
  $(".toast")?.remove(); clearTimeout(toastTimer);
  const t = document.createElement("div");
  t.className = "toast" + (bad ? " bad" : ""); t.textContent = msg; t.setAttribute("role", bad ? "alert" : "status");
  document.body.append(t); toastTimer = setTimeout(() => t.remove(), bad ? 8000 : 3000);
}
const guard = fn => async (...a) => { try { await fn(...a); } catch (e) { if (e.status !== 401) toast(e.message, true); } };
async function download(path) {   // 오류를 화면에 보여 주기 위해 먼저 받는다
  const r = await fetch(path);
  if (!r.ok) { let m = "내려받지 못했습니다."; try { m = (await r.json()).detail; } catch { /* 본문 없음 */ } throw new Error(m); }
  const cd = r.headers.get("Content-Disposition") || "", m = cd.match(/filename\*=(?:UTF-8|utf-8)''([^;]+)/) || cd.match(/filename="?([^";]+)/);
  const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = m ? decodeURIComponent(m[1]) : "download"; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}

// ---------------------------------------------------------------- 로그인
function showLogin(msg = "") {
  me = null; state = null; current = null; openForm = null;
  $("#detail").innerHTML = '<div class="empty">왼쪽 사건 목록에서 검토할 사건을 고르세요. 새 보고서는 그 아래 ‘새 보고서 올리기’에서 올립니다.</div>'; $("#view-results").innerHTML = ""; $("#view-admin").innerHTML = "";
  $("#app").hidden = true; $("#login").hidden = false; $("#login-form").hidden = false; $("#pw-form").hidden = true;
  $("#login-form .err").textContent = msg; $("#l-user").focus();
}
function showPassword(forced) {
  $("#app").hidden = true; $("#login").hidden = false; $("#login-form").hidden = true; $("#pw-form").hidden = false;
  $("#pw-form").reset(); $("#pw-form .err").textContent = ""; $("#pw-cancel").hidden = forced;
  $("#pw-why").textContent = forced ? "임시 비밀번호입니다. 새 비밀번호로 바꿔야 시작할 수 있습니다." : "바꾸면 다른 기기의 로그인은 모두 풀립니다.";
  $("#p-cur").focus();
}
async function enter() {
  if (me.must_change) return showPassword(true);
  $("#login").hidden = true; $("#app").hidden = false;
  $("#who").textContent = `${me.name} (${ROLE[me.role]})`;
  $$("[data-role]").forEach(el => el.hidden = !can(el.dataset.role));
  showTab("review"); loadModels(); await loadCases();
}
$("#login-form").onsubmit = async e => {
  e.preventDefault(); const err = $("#login-form .err"); err.textContent = "";
  try { me = await api("/api/login", {username: $("#l-user").value.trim(), password: $("#l-pass").value}); e.target.reset(); await enter(); }
  catch (x) { err.textContent = x.message; $("#l-pass").value = ""; }
};
$("#pw-form").onsubmit = async e => {
  e.preventDefault(); const err = $("#pw-form .err"); err.textContent = "";
  if ($("#p-new").value !== $("#p-new2").value) { err.textContent = "새 비밀번호 두 개가 다릅니다."; return; }
  try { await api("/api/password", {current: $("#p-cur").value, new: $("#p-new").value}); me.must_change = false; e.target.reset(); await enter(); toast("비밀번호를 바꿨습니다."); }
  catch (x) { err.textContent = x.message; }
};
$("#pw-open").onclick = () => showPassword(false);
$("#pw-cancel").onclick = () => { $("#login").hidden = true; $("#app").hidden = false; };
$("#logout").onclick = guard(async () => { await api("/api/logout", {}); showLogin(); });

// ---------------------------------------------------------------- 모델·업로드
async function loadModels() {
  if (!me || me.must_change) return;
  try {
    const r = await api("/api/models"); models = r.models;
    const bad = models.filter(m => m.status !== "ok");
    $("#health").className = "chip " + (bad.length ? "bad" : "ok");
    $("#health").textContent = bad.length ? (bad.length === models.length ? "● 모델 연결 안 됨" : `● 모델 ${bad.length}개 연결 안 됨`) : "● 모델 준비됨";
    $("#health").title = models.map(m => `${m.label}: ${m.status}`).join("\n");
    const sel = $("#u-model"), keep = sel.value;
    sel.innerHTML = models.map(m => `<option value="${esc(m.key)}">${esc(m.label)}</option>`).join("");
    if (models.some(m => m.key === keep)) sel.value = keep;
    note();
  } catch { $("#health").className = "chip bad"; $("#health").textContent = "● 서버 연결 안 됨"; }
}
const note = () => { $("#model-note").textContent = models.find(m => m.key === $("#u-model").value)?.note || ""; };
$("#u-model").onchange = note;
const FN_RE = /^(\d{4}-\d{2}-\d{2})_([^_]+)_([^_]+)_(.+?)(?:\.pdf)?$/i;
$("#u-file").onchange = e => {
  const f = e.target.files[0], form = $("#upload");
  for (const n of ["event_date", "plant", "unit", "title"]) form.elements[n].value = "";
  if (!f) { $("#parsed").innerHTML = ""; return; }
  const m = f.name.normalize("NFC").match(FN_RE);
  if (m) {
    [form.elements.event_date.value, form.elements.plant.value, form.elements.unit.value] = [m[1], m[2], m[3]];
    form.elements.title.value = m[4].replace(/_/g, " ");
    $("#parsed").innerHTML = '<span class="chip ok">✓ 파일명에서 자동 입력</span>';
  } else {
    form.elements.title.value = f.name.normalize("NFC").replace(/\.pdf$/i, "");
    $("#parsed").innerHTML = '<span class="chip warn">파일명이 규칙과 달라 직접 입력해 주세요</span>';
  }
};
$("#upload").onsubmit = async e => {
  e.preventDefault(); const form = e.target, msg = $("#upload-msg"), btn = $("button[type=submit]", form);
  const f = form.elements.file.files[0];
  if (f.size > me.max_upload_mb * 1048576) { msg.innerHTML = `<span class="err">파일이 너무 큽니다(${me.max_upload_mb}MB까지).</span>`; return; }
  btn.disabled = true; msg.textContent = "올리는 중…";
  const fd = new FormData(form);
  try {
    let r;
    try { r = await api("/api/cases", fd); }
    catch (x) {
      if (x.status !== 409 || !window.confirm(x.message + "\n\n그래도 새 사건으로 올릴까요?")) throw x;
      fd.set("allow_duplicate", "true"); r = await api("/api/cases", fd);
    }
    form.reset(); $("#parsed").innerHTML = ""; note(); msg.textContent = `${r.case_id} 분석을 시작했습니다.`; await select(r.id);
  } catch (x) { msg.innerHTML = `<span class="err">${esc(x.message)}</span>`; }
  btn.disabled = false;
};

// ---------------------------------------------------------------- 사건 목록
const busy = s => s === "queued" || s === "running";
const evLine = c => [c.event_date, c.plant, c.unit].filter(Boolean).join(" · ");
function eta(p) {
  if (p.status !== "running" || !p.done || !p.phase_started || p.phase === "문단 분리") return "";
  const left = (Date.now() / 1000 - p.phase_started) / p.done * (p.total - p.done);
  return ` · 약 ${left > 90 ? Math.round(left / 60) + "분" : Math.round(Math.max(0, left)) + "초"} 남음`;
}
const progress = p => `<div class="bar"><div style="width:${Math.round(100 * p.done / Math.max(1, p.total))}%"></div></div>
  <div class="muted" style="margin-top:4px">${p.status === "queued" ? "앞 사건을 기다리는 중" : `${esc(p.phase)} ${p.done}/${p.total}${eta(p)}`}</div>`;
function caseChip(c) {
  if (c.finalized_at) return '<span class="chip ok">목록 등록</span>';
  if (c.status !== "done") return `<span class="chip ${c.status === "error" ? "bad" : c.status === "cancelled" ? "warn" : "info"}">${RUN[c.status]}</span>`;
  return c.reviewed === c.candidates ? `<span class="chip ok">검토 완료 ${c.reviewed}/${c.candidates}</span>` : `<span class="chip warn">검토 ${c.reviewed}/${c.candidates}</span>`;
}
async function loadCases() {
  if (!me) return;
  const r = await api(`/api/cases?limit=${caseLimit}&q=${encodeURIComponent($("#case-q").value.trim())}`);
  $("#cases").innerHTML = r.items.map(c => `<button class="case-item ${c.id === current ? "sel" : ""}" data-id="${c.id}">
      <div class="t"><b>${esc(c.title)}</b></div><div class="d">${esc(evLine(c) || "-")}</div>
      <div class="t" style="margin-top:4px">${caseChip(c)}<span class="muted">${esc(c.case_id)}</span></div>
      ${busy(c.status) ? progress(c) : ""}</button>`).join("") || '<div class="muted">사건이 없습니다.</div>';
  if (r.total > r.items.length) $("#cases").insertAdjacentHTML("beforeend", `<button class="btn-full" id="more">더 보기 (${r.items.length}/${r.total})</button>`);
  $$(".case-item").forEach(el => el.onclick = guard(() => select(el.dataset.id)));
  if ($("#more")) $("#more").onclick = guard(() => { caseLimit = Math.min(200, caseLimit + 50); return loadCases(); });
  $("#res-count").textContent = r.finalized;
}
let qTimer; $("#case-q").oninput = () => { clearTimeout(qTimer); qTimer = setTimeout(guard(loadCases), 250); };
async function select(id) { if (!leaveForm()) return; current = id; viewRun = null; openForm = null; expanded.clear(); await refresh(); await loadCases(); }
async function refresh() {
  if (!current) return; const id = current, run = viewRun;
  const s = await api(`/api/cases/${id}` + (run ? `?run=${run}` : ""));
  if (id === current && run === viewRun) { state = s; render(); }
}
const formDirty = () => openForm && (openForm.touched || $$(".form textarea").some(x => x.value !== x.defaultValue));
const leaveForm = () => !formDirty() || window.confirm("저장하지 않은 검토 내용이 있습니다. 버리고 이동할까요?");
window.addEventListener("beforeunload", e => { if (formDirty()) e.preventDefault(); });

// ---------------------------------------------------------------- 사건 상세
const meter = v => v == null ? '<span class="muted">-</span>' : `<span class="meter" title="모델이 계산한 취약 확률"><span class="track"><div style="width:${Math.round(100 * v)}%"></div></span>${v.toFixed(3)}</span>`;
function evHtml(evs) {
  if (!evs || !evs.length) return '<div class="muted">근거 없음</div>';
  return evs.map(e => `<div class="ev ${e.found ? "" : "nf"}"><div class="ev-meta"><b>${esc(e.para_id) || "(문단 ID 없음)"}</b>
      ${e.pdf_page ? `<span>PDF ${e.pdf_page}쪽 · ${e.print_page ? "인쇄 " + e.print_page + "쪽" : "인쇄 없음"} · §${esc(e.section)}</span>` : '<span class="chip bad">없는 문단</span>'}
      ${e.found ? '<span class="chip ok">원문 일치</span>' : '<span class="chip bad">원문 불일치</span>'}
      ${e.pdf_page ? `<a href="#" class="link" data-para="${esc(e.para_id)}">문단 보기</a>` : ""}</div>
    <div class="ev-q">${esc(e.quote)}</div><div class="para" hidden></div></div>`).join("");
}
const editable = () => can("reviewer") && state.run.id === state.current_run && state.run.status === "done" && !state.finalized_at && !state.archived_at && !state.runs.some(r => busy(r.status));
function attrCard(a) {
  const rv = a.review, gen = a.gen || {}, edit = editable(), open = openForm && openForm.code === a.code;
  const collapsed = rv && !expanded.has(a.code) && !open;
  let body = "", foot = "";
  if (a.vulnerable) body += `<div class="blk"><div class="blk-h">모델 사유</div><div class="rationale">${gen.parse_ok === false ? '<span class="chip warn">형식이 맞지 않는 답</span> ' : ""}${esc(gen.rationale ?? "(생성 전)")}</div></div>
      <div class="blk"><div class="blk-h">모델 근거${open && openForm.act === "modify" ? " (모델이 낸 원본 기록입니다. 아래 양식에서 고치거나 지우세요)" : ""}</div>${evHtml(gen.evidence)}</div>`;
  if (rv && (rv.action === "modify" || rv.action === "add")) body += `<div class="blk"><div class="blk-h">검토자 사유</div><div class="rationale">${esc(rv.rationale)}</div></div>
      <div class="blk"><div class="blk-h">검토자 근거</div>${evHtml(rv.evidence)}</div>`;
  if (rv && rv.reason) body += `<div class="blk"><div class="blk-h">${ACT[rv.action]} 이유</div><div class="review-note">${esc(rv.reason)}</div></div>`;
  if (rv) foot = `<span class="chip ${rv.action === "drop" ? "bad" : "ok"}">${ACT[rv.action]}</span><span class="muted">${esc(rv.reviewer_name)} · ${esc(rv.at)}</span><span class="grow"></span>
      <button class="ghost" data-toggle>${collapsed ? "펼치기 ▾" : "접기 ▴"}</button><button class="ghost" data-hist>이력</button>${edit && !open ? `${rv.action === "modify" || rv.action === "add" ? `<button class="sm" data-act="${rv.action}">다시 고치기</button>` : ""}<button class="sm" data-act="clear">검토 취소</button>` : ""}`;
  else if (a.vulnerable && edit && !open) foot = `<span class="muted">이 판정을</span><span class="grow"></span><button class="ghost" data-hist>이력</button>
      <button class="ok" data-act="confirm">✓ 확정</button><button class="warn" data-act="modify">수정</button><button class="bad" data-act="drop">드랍</button>`;
  return `<div class="attr ${rv ? "s-" + rv.action : a.vulnerable ? "pending" : ""} ${collapsed ? "collapsed" : ""}" data-code="${a.code}">
    <div class="attr-top"><div class="code">${a.code}</div><div class="title"><div class="name">${esc(a.name)} <span class="chip">${a.principle} · ${esc(a.principle_name)}</span>
      ${a.warnings.map(w => `<span class="chip warn">${esc(w)}</span>`).join("")}</div><div class="def">${esc(a.definition)}</div></div><div class="right">${meter(a.p_weak)}</div></div>
    <div class="attr-body">${body}<div class="hist" hidden></div></div>${open ? formHtml(a, openForm.act) : ""}${foot ? `<div class="attr-foot">${foot}</div>` : ""}</div>`;
}
// 근거: 문단 ID는 사람이 적지 않는다. 문단을 골라 넣거나, 붙여 넣은 문장으로 문단을 찾는다.
let paras = [], parasErr = "";
const norm = s => String(s ?? "").normalize("NFC").replace(/\s+/g, "");
const paraOf = id => paras.find(p => p.para_id === id);
const where = p => `PDF ${p.pdf_page}쪽 · ${p.print_page ? "인쇄 " + p.print_page + "쪽" : "인쇄 없음"}${p.section ? " · §" + p.section : ""}`;
const evRow = e => `<div class="evrow"><div><div class="ev-meta" data-src></div><input type="hidden" name="pid" value="${esc(e.para_id)}">
  <textarea name="quote" rows="3" aria-label="인용문" placeholder="보고서 문장을 그대로 붙여 넣으면 문단을 자동으로 찾습니다">${esc(e.quote)}</textarea></div><button type="button" class="sm bad" data-delev aria-label="이 근거 삭제">✕ 삭제</button></div>`;
function syncEv(row, typed) {
  const pid = $("[name=pid]", row), q = norm($("[name=quote]", row).value), has = p => p && norm(p.text).includes(q);
  if (q && (typed || !pid.value) && !has(paraOf(pid.value))) { const hit = paras.find(has); if (hit) pid.value = hit.para_id; }
  const p = paraOf(pid.value);
  $("[data-src]", row).innerHTML = (p ? `<b>${esc(p.para_id)}</b><span>${esc(where(p))}</span>` : "")
    + (!q ? '<span class="chip">인용문을 넣으세요</span>' : !paras.length ? `<span class="chip warn">${parasErr ? "문단 목록이 없어 확인하지 못함" : "확인 중"}</span>` : has(p) ? '<span class="chip ok">원문 일치</span>'
      : `<span class="chip bad">${p ? "이 문단에 없는 문장" : "보고서에서 찾지 못한 문장"}</span><span>여러 문단에 걸친 문장이면 문단별로 나눠 넣으세요.</span>`);
}
function paraList(f) {
  if (!paras.length) { // 목록을 못 받은 것과 찾는 문단이 없는 것을 구별한다
    $("[data-plist]", f).innerHTML = `<div class="${parasErr ? "err" : "muted"}" style="padding:12px">${esc(parasErr || "문단을 불러오는 중입니다.")}</div>`;
    $("[data-pcount]", f).textContent = ""; return;
  }
  const words = $("[data-pq]", f).value.split(/\s+/).map(w => norm(w).toLowerCase()).filter(Boolean);
  const hits = paras.filter(p => { const t = norm(where(p) + p.text).toLowerCase(); return words.every(w => t.includes(w)); });
  $("[data-plist]", f).innerHTML = hits.map(p => `<div class="pitem" data-pid="${esc(p.para_id)}"><div class="ev-meta"><b>${esc(p.para_id)}</b><span>${esc(where(p))}</span>
      ${p.method === "ocr" ? '<span class="chip warn">문자 인식</span>' : ""}<span class="grow"></span><button type="button" class="sm" data-pick>근거로 넣기</button></div><div class="ptext">${esc(p.text)}</div></div>`).join("")
    || '<div class="muted" style="padding:12px">찾는 문단이 없습니다.</div>';
  $("[data-pcount]", f).textContent = `${hits.length} / ${paras.length}개 문단`;
}
// 문단 안에서 끌어 고른 글자가 있으면 그 부분만, 없으면 문단 전체
function pickedText(item, p) {
  const s = getSelection(), box = $(".ptext", item);
  return s.rangeCount && !s.isCollapsed && box.contains(s.anchorNode) && box.contains(s.focusNode) && s.toString().trim() || p.text;
}
async function bindEvidence(f) {
  paras = []; parasErr = "";
  const evs = $(".evs", f), picker = $(".picker", f);
  const wire = row => {
    $("[data-delev]", row).onclick = () => { row.remove(); openForm.touched = true; };
    $("[name=quote]", row).oninput = () => syncEv(row, true); syncEv(row);
  };
  $$(".evrow", evs).forEach(wire); // 처음부터 들어 있던 근거도 지우고 고칠 수 있게
  const add = e => { evs.insertAdjacentHTML("beforeend", evRow(e)); openForm.touched = true; wire(evs.lastElementChild); return evs.lastElementChild; };
  $("[data-addev]", f).onclick = () => { picker.hidden = !picker.hidden; if (!picker.hidden) $("[data-pq]", f).focus(); };
  $("[data-paste]", f).onclick = () => $("[name=quote]", add({})).focus();
  $("[data-pq]", f).oninput = () => paraList(f);
  const list = $("[data-plist]", f);
  list.onmousedown = e => { if (e.target.closest("[data-pick]")) e.preventDefault(); }; // 끌어 고른 글자가 풀리지 않게
  list.onclick = e => {
    const b = e.target.closest("[data-pick]"); if (!b) return;
    const item = b.closest(".pitem"), p = paraOf(item.dataset.pid);
    add({para_id: p.para_id, quote: pickedText(item, p)}); getSelection().removeAllRanges(); toast("근거로 넣었습니다.");
  };
  const id = current; let got = [], err = "";
  try { got = await api(`/api/cases/${id}/paragraphs`); if (!got.length) err = "이 사건에는 저장된 문단이 없습니다."; }
  catch (e) { err = "문단 목록을 불러오지 못했습니다. " + (e.status === 404 ? "앱이 이전 버전으로 켜져 있습니다. 앱을 껐다가 다시 켜 주세요." : e.message); }
  if (id !== current || !f.isConnected) return;
  paras = got; parasErr = err;
  $$(".evrow", evs).forEach(r => syncEv(r)); paraList(f);
}
function formHtml(a, act) {
  const rv = a.review, own = rv && rv.action === act ? rv : null; // 이미 저장한 수정·추가를 다시 고칠 때는 그 내용에서 시작
  const src = own || (act === "modify" ? a.gen : null) || {}, text = act !== "drop", evs = src.evidence || [];
  return `<div class="form">${text ? `<label>사유 <span style="color:var(--bad)">*</span></label><textarea name="rationale" rows="3">${esc(src.rationale)}</textarea>
      <label>근거 <span class="muted" style="font-weight:400">맞지 않는 근거는 오른쪽 "✕ 삭제"로 지우세요. 문단 ID와 쪽수는 자동으로 들어갑니다.</span></label><div class="evs">${evs.map(evRow).join("")}</div>
      <div class="ev-add"><button type="button" class="sm" data-addev>+ 근거 추가 (문단에서 고르기)</button><button type="button" class="ghost" data-paste>문장 직접 붙여넣기</button></div>
      <div class="picker" hidden><div class="picker-h"><input type="text" data-pq aria-label="문단 찾기" placeholder="낱말이나 쪽수로 찾기 (예: 운전원 절차서, 5쪽)"><span class="muted" data-pcount></span></div>
        <div class="hint">필요한 문장만 마우스로 끌어 고른 뒤 "근거로 넣기"를 누르세요. 고르지 않으면 문단 전체가 들어갑니다.</div><div class="plist" data-plist><div class="muted" style="padding:12px">문단을 불러오는 중입니다.</div></div></div>` : ""}
    <label>${ACT[act]} 이유 <span style="color:var(--bad)">*</span></label><textarea name="reason" rows="2" placeholder="필수 입력">${esc(own?.reason)}</textarea>
    <div class="form-actions"><button class="primary" data-submit="${act}">${ACT[act]} 저장</button><button data-cancel>취소</button></div><div class="err" role="alert"></div></div>`;
}
function render() {
  const s = state, run = s.run, last = s.runs[0], latestBusy = busy(last.status), edit = editable(), isCurrent = run.id === s.current_run;
  const cands = s.attributes.filter(a => a.vulnerable), added = s.attributes.filter(a => !a.vulnerable && a.review);
  const rest = s.attributes.filter(a => !a.vulnerable && !a.review).sort((x, y) => (y.p_weak ?? 0) - (x.p_weak ?? 0));
  const reviewed = cands.filter(a => a.review).length, left = cands.length - reviewed, m = s.meta || {};
  let h = `<div class="case-head"><h2>${esc(s.title)} ${s.finalized_at ? '<span class="chip ok">목록 등록됨</span>' : `<span class="chip ${run.status === "error" ? "bad" : "info"}">${RUN[run.status]}</span>`}</h2>
    <div class="meta"><b style="color:var(--sub)">${esc(evLine(s) || "-")}</b> · ${esc(s.case_id)}</div>
    <div class="meta">${esc(s.filename)} · ${esc(s.uploaded_by)} · ${esc(s.uploaded_at)}${m.pages ? ` · ${m.pages}쪽 · 문단 ${m.paragraphs}개` : ""}</div>
    <div class="meta" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px">
      <select id="run-sel" aria-label="분석 선택">${s.runs.map(r => `<option value="${r.id}" ${r.id === run.id ? "selected" : ""}>분석 ${r.id}${r.id === s.current_run ? " (현재)" : ""} · ${esc(r.model_label)} · ${RUN[r.status]} · ${esc(r.created_at)}</option>`).join("")}</select>
      <button class="sm" id="pdf">원본 PDF</button>
      ${can("reviewer") && !s.finalized_at && !s.archived_at ? `<button class="sm" id="edit-info">정보 수정</button>${latestBusy ? '<button class="sm bad" id="cancel">분석 취소</button>' : '<button class="sm" id="rerun">다시 분석</button>'}` : ""}
      ${can("admin") && !latestBusy ? `<button class="sm" id="archive">${s.archived_at ? "보관 해제" : "보관"}</button>` : ""}</div><div id="info-form"></div>`;
  if (m.ocr_pages?.length) h += `<div class="notice warn">스캔된 쪽을 문자 인식으로 읽었습니다: ${m.ocr_pages.join(", ")}쪽. 글자가 틀릴 수 있으니 원본과 비교하세요.</div>`;
  if (m.low_text_pages?.length) h += `<div class="notice warn">글자를 거의 읽지 못한 쪽: ${m.low_text_pages.join(", ")}쪽. 그림이나 표만 있는 쪽일 수 있으며, 판정에 쓰이지 않았습니다.</div>`;
  if (!isCurrent) h += '<div class="notice warn">이전 분석을 보고 있습니다. 검토는 현재 분석에서만 할 수 있습니다.</div>';
  if (last.status === "error" || last.status === "cancelled") h += `<div class="notice bad">${last.status === "error" ? `분석 ${last.id} 오류: ${esc(last.error)}` : `분석 ${last.id}을(를) 취소했습니다.`}
      ${can("reviewer") && !s.finalized_at ? '<button class="sm" id="retry" style="margin-left:8px">이어서 다시 시도</button>' : ""}</div>`;
  if (latestBusy) h += `<div style="margin-top:12px">${progress(last)}</div>`;
  h += "</div>";
  if (run.status === "done") {
    h += `<div class="toolbar"><span class="count">취약 후보 ${cands.length}개 중 <span style="color:${left ? "var(--warn)" : "var(--ok)"}">${reviewed}개 검토</span></span>
      ${added.length ? `<span class="chip info">검토자 추가 ${added.length}</span>` : ""}
      <span class="grow muted">${s.finalized_at ? `${esc(s.finalized_by)} · ${esc(s.finalized_at)} 등록` : left ? "후보를 모두 검토하면 목록에 등록할 수 있습니다." : "후보 검토가 끝났습니다. 아래 나머지 속성에 놓친 것이 없는지도 확인하세요."}</span>
      ${isCurrent ? `<button id="export" ${left ? "disabled" : ""}>사건 엑셀</button>` : ""}
      ${can("reviewer") && isCurrent && !s.archived_at ? (s.finalized_at ? '<button id="unfinalize">등록 취소</button>' : `<button class="primary" id="finalize" ${left || !edit ? "disabled" : ""}>검토 완료 · 목록 등록</button>`) : ""}</div>`;
  }
  if (run.status === "done" || cands.length) {
    h += `<div class="section-h"><h3>취약 후보</h3><span class="muted">취약 확률 ${run.threshold} 이상</span></div>` + (cands.map(attrCard).join("") || '<div class="empty" style="padding:32px">모델이 취약으로 판정한 속성이 없습니다.</div>');
    if (added.length) h += '<div class="section-h"><h3>검토자가 추가한 속성</h3></div>' + added.map(attrCard).join("");
    if (run.status === "done" && rest.length) h += `<div class="section-h"><h3>나머지 속성</h3><span class="muted">모델은 취약한 속성을 놓칠 수 있습니다. 확률이 높은 순서이니 위쪽부터 확인하세요.</span></div>
      <div class="tbl"><div class="row head"><span>코드</span><span>속성</span><span>취약 확률</span><span></span></div>${rest.map(a => {
        const open = openForm && openForm.code === a.code;
        return `<div data-code="${a.code}"><div class="row"><span class="code">${a.code}</span><span><span class="nm">${esc(a.name)}</span> <span class="chip">${a.principle}</span><div class="df">${esc(a.definition)}</div></span>
          <span>${meter(a.p_weak)}</span><span>${edit && !open ? '<button class="sm" data-act="add">추가</button>' : ""}</span></div>${open ? formHtml(a, "add") : ""}</div>`;
      }).join("")}</div>`;
  }
  $("#detail").innerHTML = h; bind();
}
function bind() {
  const d = $("#detail"), on = (id, fn) => { const el = $(id, d); if (el) el.onclick = guard(fn); }, codeOf = b => b.closest("[data-code]").dataset.code;
  const act = async (path, body, msg) => { await api(`/api/cases/${current}/${path}`, body); openForm = null; if (msg) toast(msg); await refresh(); await loadCases(); };
  $("#run-sel", d).onchange = guard(async e => { if (!leaveForm()) { e.target.value = state.run.id; return; } openForm = null; viewRun = +e.target.value === state.current_run ? null : +e.target.value; await refresh(); });
  on("#pdf", () => download(`/api/cases/${current}/report.pdf`));
  on("#cancel", () => act("cancel", {}, "취소를 요청했습니다."));
  on("#retry", () => act("retry", {}, "끝난 부분 다음부터 이어서 합니다."));
  on("#archive", () => act("archive", {archived: !state.archived_at}, state.archived_at ? "보관을 해제했습니다." : "보관했습니다."));
  on("#finalize", () => act("finalize", {run_id: state.run.id}, "목록에 등록했습니다."));
  on("#unfinalize", () => act("finalize", {run_id: state.run.id, undo: true}, "등록을 취소했습니다."));
  on("#export", () => download(`/api/cases/${current}/export.xlsx`));
  on("#rerun", () => {
    $("#info-form").innerHTML = `<div class="inline" style="margin-top:12px"><div><label for="rr">다시 분석할 모델</label><select id="rr" class="full">${models.map(x => `<option value="${esc(x.key)}">${esc(x.label)}</option>`).join("")}</select></div>
      <button class="primary" id="rr-go">시작</button></div><div class="hint">지금 결과와 검토 이력은 이전 분석으로 남습니다. 새 결과가 나오면 검토는 처음부터 합니다.</div>`;
    $("#rr-go").onclick = guard(() => { viewRun = null; return act("rerun", {model: $("#rr").value}, "다시 분석을 시작했습니다."); });
  });
  on("#edit-info", () => {
    const f = [["event_date", "사건일자"], ["plant", "발전소"], ["unit", "호기"], ["title", "사건명"]];
    $("#info-form").innerHTML = `<div class="inline" style="margin-top:12px">${f.map(([k, l]) => `<div><label for="i-${k}">${l}</label><input type="text" id="i-${k}" value="${esc(state[k])}"></div>`).join("")}<button class="primary" id="i-go">저장</button></div>`;
    $("#i-go").onclick = guard(() => act("info", Object.fromEntries(f.map(([k]) => [k, $("#i-" + k).value.trim()])), "저장했습니다."));
  });
  const send = async (code, action, extra, btn) => {
    const a = state.attributes.find(x => x.code === code), form = btn.closest(".form"); btn.disabled = true;
    try { await act(`review/${code}`, {run_id: state.run.id, seen: a.review?.id ?? null, action, ...extra}); }
    catch (e) { btn.disabled = false; if (form) $(".err", form).textContent = e.message; else { toast(e.message, true); if (e.status === 409) await refresh(); } }
  };
  $$("[data-act]", d).forEach(b => b.onclick = () => {
    const code = codeOf(b), a = b.dataset.act;
    if (!leaveForm()) return;
    if (a === "confirm" || a === "clear") { openForm = null; return send(code, a, {}, b); }
    openForm = {code, act: a}; render(); $(".form textarea", $("#detail"))?.focus();
  });
  $$("[data-toggle]", d).forEach(b => b.onclick = () => { const c = codeOf(b); if (!leaveForm()) return; openForm = null; expanded.has(c) ? expanded.delete(c) : expanded.add(c); render(); });
  $$("[data-hist]", d).forEach(b => b.onclick = guard(async () => {
    const card = b.closest(".attr"), box = $(".hist", card), rows = await api(`/api/cases/${current}/history/${card.dataset.code}?run=${state.run.id}`);
    card.classList.remove("collapsed"); box.hidden = false;
    box.innerHTML = `<div class="blk-h" style="margin-top:12px">검토 이력</div>` + (rows.map(r => `<div>${esc(r.at)} · ${esc(r.reviewer_name)} · <b>${ACT[r.action]}</b> ${esc(r.reason)}</div>`).join("") || "<div>아직 없음</div>");
  }));
  $$("[data-cancel]", d).forEach(b => b.onclick = () => { openForm = null; render(); });
  const ef = $(".evs", d)?.closest(".form"); if (ef) guard(bindEvidence)(ef);
  $$("[data-submit]", d).forEach(b => b.onclick = () => {
    const f = b.closest(".form");
    send(codeOf(b), b.dataset.submit, {reason: $("[name=reason]", f).value, rationale: $("[name=rationale]", f)?.value || "",
      evidence: $$(".evrow", f).map(r => ({para_id: $("[name=pid]", r).value.trim(), quote: $("[name=quote]", r).value}))}, b);
  });
  $$("[data-para]", d).forEach(a => a.onclick = guard(async e => {
    e.preventDefault(); const box = $(".para", a.closest(".ev"));
    if (!box.hidden) { box.hidden = true; a.textContent = "문단 보기"; return; }
    const p = await api(`/api/cases/${current}/paragraphs/${encodeURIComponent(a.dataset.para)}`);
    box.textContent = (p.method === "ocr" ? "[문자 인식] " : "") + p.text; box.hidden = false; a.textContent = "문단 닫기";
  }));
}

// ---------------------------------------------------------------- 탭
$$(".tab").forEach(t => t.onclick = () => { if (leaveForm()) { if (openForm) { openForm = null; render(); } showTab(t.dataset.tab); } });
function showTab(name) {
  tab = name; $$(".tab").forEach(t => t.classList.toggle("on", t.dataset.tab === name));
  for (const v of ["review", "results", "admin"]) $("#view-" + v).hidden = v !== name;
  if (name === "results") guard(loadResults)(); if (name === "admin") guard(loadAdmin)();
}
let results = [];
const rf = {q: "", principle: "", plant: "", year: ""};
async function loadResults() {
  results = await api("/api/results");
  const uniq = a => [...new Set(a.filter(Boolean))].sort(), opt = (arr, cur, all) => `<option value="">${all}</option>` + arr.map(([k, l]) => `<option value="${esc(k)}" ${k === cur ? "selected" : ""}>${esc(l)}</option>`).join("");
  const pr = [...new Map(results.flatMap(c => c.items.map(i => [i.principle, `${i.principle} · ${i.principle_name}`]))).entries()];
  $("#view-results").innerHTML = `<div class="res-bar"><input type="text" id="rf-q" aria-label="결과 검색" placeholder="사건명·발전소·속성·사유 검색" value="${esc(rf.q)}">
      <select id="rf-year" aria-label="연도">${opt(uniq(results.map(c => c.event_date.slice(0, 4))).reverse().map(y => [y, y + "년"]), rf.year, "전체 연도")}</select>
      <select id="rf-plant" aria-label="발전소">${opt(uniq(results.map(c => c.plant)).map(p => [p, p]), rf.plant, "전체 발전소")}</select>
      <select id="rf-principle" aria-label="원칙">${opt(pr, rf.principle, "전체 원칙")}</select><span style="flex:1"></span>
      <button class="primary" id="res-xlsx" ${results.length ? "" : "disabled"}>전체 목록 엑셀</button></div><div id="res-body"></div>`;
  $("#rf-q").oninput = e => { rf.q = e.target.value; drawResults(); };
  for (const k of ["year", "plant", "principle"]) $("#rf-" + k).onchange = e => { rf[k] = e.target.value; drawResults(); };
  $("#res-xlsx").onclick = guard(() => download("/api/results.xlsx")); drawResults();
}
function drawResults() {
  const q = rf.q.trim().toLowerCase(), byP = {};
  const cases = results.filter(c => (!rf.plant || c.plant === rf.plant) && (!rf.year || c.event_date.startsWith(rf.year)))
    .map(c => ({...c, shown: c.items.filter(i => (!rf.principle || i.principle === rf.principle) && (!q || [c.title, c.plant, c.unit, c.case_id, i.code, i.name, i.rationale].join(" ").toLowerCase().includes(q)))}))
    .filter(c => c.shown.length || (!rf.principle && (!q || [c.title, c.plant, c.unit, c.case_id].join(" ").toLowerCase().includes(q)))).sort((a, b) => b.event_date.localeCompare(a.event_date));
  cases.forEach(c => c.shown.forEach(i => byP[i.principle] = (byP[i.principle] || 0) + 1));
  $("#res-body").innerHTML = `<div class="stats"><div class="stat"><div class="v">${cases.length}</div><div class="k">사건</div></div>
      <div class="stat"><div class="v">${cases.reduce((n, c) => n + c.shown.length, 0)}</div><div class="k">취약 속성</div></div>
      <div class="stat" style="flex:1"><div class="k" style="margin-bottom:6px">원칙별</div><div class="pstat">${Object.entries(byP).sort((a, b) => b[1] - a[1]).map(([p, n]) => `<span class="chip info">${p} ${n}</span>`).join("") || '<span class="muted">-</span>'}</div></div></div>`
    + (cases.map(c => `<div class="rcase"><div class="rcase-h"><span class="date">${esc(c.event_date || "날짜 없음")}</span><span>${esc([c.plant, c.unit].filter(Boolean).join(" "))}</span><span class="nm">${esc(c.title)}</span>
        <span class="chip ${c.items.length ? "bad" : ""}">취약 ${c.items.length}</span>${c.dropped.length ? `<span class="muted">드랍 ${c.dropped.join(", ")}</span>` : ""}<span style="flex:1"></span>
        <span class="muted">${esc(c.case_id)} · ${esc(c.finalized_by)} · ${esc(c.finalized_at)}</span><button class="sm" data-open="${c.id}">검토 화면</button></div>
      ${c.shown.map(i => `<div class="ritem"><div><span class="ac">${i.code}</span> ${esc(i.name)}<div class="muted">${i.principle} · ${esc(i.principle_name)}</div><span class="chip ${i.action === "confirm" ? "ok" : "info"}" style="margin-top:4px">${i.action_ko}</span></div>
        <div class="rat">${esc(i.rationale)}</div><div class="src">${i.evidence.map(e => `<div>${e.found ? "일치" : '<span style="color:var(--bad)">불일치</span>'} · ${esc(e.para_id)}${e.pdf_page ? ` · PDF ${e.pdf_page}쪽` : ""}</div>`).join("") || "근거 없음"}</div></div>`).join("") || '<div class="ritem"><div class="muted">취약 속성 없음</div></div>'}</div>`).join("")
      || `<div class="empty">${results.length ? "조건에 맞는 결과가 없습니다." : "아직 등록된 사건이 없습니다."}</div>`);
  $$("[data-open]").forEach(b => b.onclick = guard(() => { showTab("review"); return select(b.dataset.open); }));
}

// ---------------------------------------------------------------- 관리
async function loadAdmin() {
  const [users, stats, log, arch] = await Promise.all([api("/api/users"), api("/api/stats"), api("/api/audit?limit=100"), api("/api/cases?archived=true&limit=200")]);
  const role = (r, id) => `<select ${id ? `data-urole="${id}"` : 'id="n-role"'} aria-label="역할">${Object.entries(ROLE).map(([k, l]) => `<option value="${k}" ${k === r ? "selected" : ""}>${l}</option>`).join("")}</select>`;
  const pct = (a, b) => b ? Math.round(100 * a / b) + "%" : "-";
  $("#view-admin").innerHTML = `<h2>사용자</h2><div class="scroll"><table class="grid"><tr><th>아이디</th><th>이름</th><th>역할</th><th>상태</th><th></th></tr>
    ${users.map(u => `<tr><td>${esc(u.username)}</td><td>${esc(u.name)}</td><td>${role(u.role, u.id)}</td><td>${u.active ? '<span class="chip ok">사용</span>' : '<span class="chip bad">중지</span>'} ${u.must_change ? '<span class="chip warn">임시 비밀번호</span>' : ""}</td>
      <td><button class="sm" data-uact="${u.id}" data-to="${!u.active}">${u.active ? "중지" : "사용"}</button> <button class="sm" data-upw="${u.id}">비밀번호 초기화</button></td></tr>`).join("")}</table></div>
    <form id="new-user" class="inline" style="margin-top:12px"><div><label for="n-id">아이디</label><input type="text" id="n-id" required></div><div><label for="n-name">이름</label><input type="text" id="n-name" required></div>
      <div><label for="n-role">역할</label>${role("reviewer")}</div><div><label for="n-pw">임시 비밀번호</label><input type="password" id="n-pw" autocomplete="new-password" required></div><button class="primary">사용자 추가</button></form>
    <form id="reset-pw" class="inline" style="margin-top:12px" hidden><div><label for="r-pw">새 임시 비밀번호</label><input type="password" id="r-pw" autocomplete="new-password" required></div><button class="primary">초기화</button></form>
    <h2>모델과 검토자의 일치</h2><div class="muted" style="margin-bottom:8px">목록에 등록된 사건만 계산합니다. 검토자가 추가하지 않은 놓침은 여기에 나타나지 않으므로 정확도로 쓰면 안 됩니다.</div>
    <div class="scroll"><table class="grid"><tr><th>모델</th><th>사건</th><th>확정·수정</th><th>드랍</th><th>검토자 추가</th><th>후보 유지율</th></tr>
      ${Object.entries(stats).map(([k, s]) => `<tr><td>${esc(k)}</td><td>${s.cases}</td><td>${s.kept}</td><td>${s.dropped}</td><td>${s.added}</td><td>${pct(s.kept, s.kept + s.dropped)}</td></tr>`).join("") || '<tr><td colspan="6">등록된 사건이 없습니다.</td></tr>'}</table></div>
    <div style="margin-top:12px"><button id="fb">검토 결과 내보내기(재학습 자료)</button></div>
    <h2>보관된 사건</h2>${arch.items.map(c => `<div><a href="#" class="link" data-arch="${c.id}">${esc(c.case_id)} ${esc(c.title)}</a></div>`).join("") || '<div class="muted">없음</div>'}
    <h2>감사 기록 <span class="chip ${log.ok ? "ok" : "bad"}">${log.ok ? "변조 없음" : "문제 발견"}</span></h2><div class="muted" style="margin-bottom:8px">${log.count}건 · 마지막 해시 ${esc(log.last_hash.slice(0, 16))}${log.ok ? "" : " · " + esc(log.problems.join(", "))}</div>
    <div class="scroll"><table class="grid"><tr><th>시각</th><th>사용자</th><th>주소</th><th>동작</th><th>대상</th><th>내용</th></tr>
      ${log.items.map(a => `<tr><td>${esc(a.at)}</td><td>${esc(a.username)}</td><td>${esc(a.ip)}</td><td>${esc(a.action)}</td><td>${esc(a.target)}</td><td>${a.detail === "{}" ? "" : esc(a.detail)}</td></tr>`).join("")}</table></div>`;
  const post = (path, body, msg) => guard(async () => { try { await api(path, body); toast(msg); } finally { if (me) await loadAdmin(); } })();
  $$("[data-urole]").forEach(s => s.onchange = () => post(`/api/users/${s.dataset.urole}`, {role: s.value}, "역할을 바꿨습니다."));
  $$("[data-uact]").forEach(b => b.onclick = () => post(`/api/users/${b.dataset.uact}`, {active: b.dataset.to === "true"}, "저장했습니다."));
  $$("[data-upw]").forEach(b => b.onclick = () => { const f = $("#reset-pw"); f.hidden = false; f.dataset.uid = b.dataset.upw; $("#r-pw").focus(); });
  $("#reset-pw").onsubmit = guard(async e => { e.preventDefault(); await api(`/api/users/${e.target.dataset.uid}`, {password: $("#r-pw").value}); toast("초기화했습니다. 다음 로그인 때 새 비밀번호로 바꿔야 합니다."); await loadAdmin(); });
  $("#new-user").onsubmit = guard(async e => { e.preventDefault(); await api("/api/users", {username: $("#n-id").value.trim(), name: $("#n-name").value.trim(), role: $("#n-role").value, password: $("#n-pw").value}); toast("추가했습니다."); await loadAdmin(); });
  $("#fb").onclick = guard(() => download("/api/feedback.jsonl"));
  $$("[data-arch]").forEach(a => a.onclick = guard(e => { e.preventDefault(); showTab("review"); return select(a.dataset.arch); }));
}

// ---------------------------------------------------------------- 시작
(async () => { try { me = await api("/api/me"); await enter(); } catch { showLogin(); } })();
setInterval(loadModels, 20000);
let polling = false;
setInterval(async () => {
  if (!me || me.must_change || polling || document.hidden || tab !== "review") return;
  polling = true;
  try { await loadCases(); if (state && !openForm && state.runs.some(r => busy(r.status)) && !$("#info-form")?.innerHTML) await refresh(); } catch { /* 다음 주기에 다시 */ }
  polling = false;
}, 3000);
