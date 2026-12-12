const $ = (id) => document.getElementById(id);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));

function showError(message) {
  const box = $("error");
  box.textContent = message;
  box.classList.remove("hidden");
}

function clearError() {
  $("error").classList.add("hidden");
}

async function loadSample() {
  const response = await fetch("/sample");
  const data = await response.json();
  $("case-json").value = JSON.stringify(data, null, 2);
}

function renderResult(data) {
  $("result-badge").textContent = data.status || "model_validated";
  $("result-badge").classList.remove("muted");
  const counts = (data.facts || {}).counts || {};
  $("review-result").classList.remove("empty");
  $("review-result").innerHTML = `
    <div class="result-line"><b>复核编号</b><span>${esc(data.review_id)}</span></div>
    <div class="result-line"><b>必备命中</b><span>${esc(counts.must_hit)} / ${esc(counts.must_total)} 项</span></div>
    <div class="result-line"><b>加分命中</b><span>${esc(counts.nice_hit)} / ${esc(counts.nice_total)} 项</span></div>
    <div class="result-line"><b>硬匹配分 / 结论</b><span>${esc(data.score_total)} 分 / ${esc(data.verdict)}</span></div>
    <div class="inline"><a class="button primary" href="/reviews/${encodeURIComponent(data.review_id)}">打开对照卡</a></div>`;
  const plan = data.agent_plan || {};
  $("plan-summary").innerHTML = plan.tool_calls
    ? `<p class="muted">证据 ${esc(plan.step_count)} 步 / 工具 ${esc(plan.tool_calls)} 次：${esc((plan.tools || []).join(" → "))}</p>`
    : "";
}

async function runAgent() {
  clearError();
  let payload;
  try {
    payload = JSON.parse($("case-json").value);
  } catch (error) {
    showError(`JSON 解析失败：${error.message}`);
    return;
  }
  const button = $("run-agent");
  button.disabled = true;
  button.textContent = "模型查证据中…";
  try {
    const response = await fetch("/agent/cards", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      const detail = data.detail;
      showError(typeof detail === "string" ? detail : JSON.stringify(detail));
      return;
    }
    renderResult(data);
  } catch (error) {
    showError(`请求失败：${error.message}`);
  } finally {
    button.disabled = false;
    button.textContent = "让模型开始对照";
  }
}

$("load-sample").addEventListener("click", loadSample);
$("run-agent").addEventListener("click", runAgent);

