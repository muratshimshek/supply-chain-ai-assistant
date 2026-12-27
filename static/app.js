"use strict";

const $ = id => document.getElementById(id);
const element = (tag, text = "", cls = "") => {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
};

let session;
function signOut(reason = "") {
  session?.controller.abort();
  clearTimeout(session?.expiry);
  clearInterval(session?.poll);
  closePreview();
  closeDecision();
  session?.timers?.forEach(clearTimeout);
  session?.urls?.forEach(url => URL.revokeObjectURL(url));
  session = null;
  $("filter").value = "";
  $("pins").hidden = true;
  $("refresh").classList.remove("busy");
  $("refresh").disabled = false;
  $("workspace").hidden = true;
  $("login").hidden = false;
  for (const form of document.forms) form.reset();
  for (const id of ["name", "role", "country", "warehouse", "cards", "tracked", "page", "toasts", "notice", "messages"]) {
    $(id).replaceChildren();
  }
  $("loginError").textContent = reason;
  $("welcome").hidden = false;
  $("clear").disabled = $("send").disabled = false;
  $("username").focus();
}
$("logout").onclick = () => signOut();

const expired = "Your session expired. Please sign in again.";
async function api(path, body) {
  const current = session;
  const headers = {};
  if (current.token) headers.Authorization = "Bearer " + current.token;
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(path, {
    method: body ? "POST" : "GET", headers, body: JSON.stringify(body),
    signal: current.controller.signal, cache: "no-store", redirect: "error"
  });
  if (response.ok) return path.endsWith("/download") ? response.blob() : response.json();
  if (response.status === 401 && current.token && current === session) signOut(expired);
  const messages = {
    401: "Invalid username or password.",
    403: "You do not have permission for this action.",
    404: path.endsWith("/download") ? "This PDF is not available yet." : path === "/reports" ? "Warehouse not found." : "Report not found.",
    409: body ? "Report state changed. Refresh before deciding." : "Report is initializing.",
    422: "Check the entered values and try again.",
    503: "Report service unavailable."
  };
  throw Object.assign(new Error(messages[response.status] || "Request failed. Please try again."), {status: response.status});
}
function failure(error) {
  return error.status ? error.message : "Unable to complete the request. Check your connection.";
}

function passwordVisible(show) {
  $("password").type = show ? "text" : "password";
  $("slash").toggleAttribute("hidden", !show);
  $("reveal").setAttribute("aria-pressed", String(show));
}
$("reveal").onclick = () => passwordVisible($("password").type === "password");
$("signin").onsubmit = async event => {
  event.preventDefault();
  const current = session = {controller: new AbortController(), reports: new Map(),
    rows: [], offset: 0, lastStatus: new Map(), submitted: new Set(), urls: new Set(), timers: new Set()};
  $("loginError").textContent = "";
  $("submitLogin").disabled = true;
  $("submitLogin").classList.add("busy");
  passwordVisible(false);
  try {
    const credentials = {username: $("username").value.trim(), password: $("password").value};
    $("password").value = "";
    current.token = (await api("/auth/login", credentials)).access_token;
    const profile = await api("/auth/me");
    if (current !== session) return;
    // The claim schedules UI cleanup only. The server validates every request.
    const payload = current.token.split(".")[1].replaceAll("-", "+").replaceAll("_", "/");
    const remaining = JSON.parse(atob(payload)).exp * 1000 - Date.now();
    if (remaining <= 0) return signOut(expired);
    current.expiry = setTimeout(() => signOut(expired), remaining);
    current.manager = ["country_manager", "global_manager"].includes(profile.role);
    $("name").textContent = profile.username;
    $("role").textContent = profile.role.replaceAll("_", " ");
    $("country").textContent = profile.country_code ?? "Unassigned";
    $("warehouse").textContent = profile.warehouse_code ?? "Unassigned";
    $("code").value = profile.warehouse_code ?? "";
    $("login").hidden = true;
    $("workspace").hidden = false;
    showReports(false);
  } catch (error) {
    if (session === current) signOut(failure(error));
  } finally {
    $("submitLogin").disabled = false;
    $("submitLogin").classList.remove("busy");
  }
};

function showReports(open) {
  $("reports").hidden = !open;
  $("chat").hidden = open;
  $("chatTab").setAttribute("aria-pressed", String(!open));
  $("reportTab").setAttribute("aria-pressed", String(open));
  clearInterval(session.poll);
  if (open) {
    renderReports();
    refreshReports();
    session.poll = setInterval(() => refreshReports(), 10000);
  } else $("message").focus();
}
$("chatTab").onclick = () => showReports(false);
$("reportTab").onclick = () => showReports(true);

// Only construct known elements. Agent text never enters an HTML parser.
function markdown(target, text) {
  let pre, list;
  for (const line of text.split(/\r?\n/)) {
    if (line.startsWith("```")) {
      pre = pre ? null : element("pre");
      if (pre) target.append(pre);
      list = null;
      continue;
    }
    if (pre) {
      pre.append(line + "\n");
      continue;
    }
    const bullet = line.match(/^\s*([-*+]|\d+\.)\s+/);
    const heading = line.match(/^(#{1,6})\s+/);
    const tag = bullet ? "li" : heading ? (heading[1].length === 1 ? "h3" : "h4") : "div";
    const row = element(tag, "", "line");
    if (bullet) {
      const type = bullet[1].endsWith(".") ? "ol" : "ul";
      if (list?.localName !== type) {
        list = element(type);
        target.append(list);
      }
      list.append(row);
    } else {
      list = null;
      target.append(row);
    }
    const content = line.slice((bullet || heading)?.[0].length || 0);
    for (const part of content.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/)) {
      if (/^\*\*[^*]+\*\*$/.test(part)) row.append(element("strong", part.slice(2,-2)));
      else if (/^`[^`]+`$/.test(part)) row.append(element("code", part.slice(1,-1)));
      else if (/^\*[^*]+\*$/.test(part)) row.append(element("em", part.slice(1,-1)));
      else row.append(part);
    }
  }
}

$("clear").onclick = () => {
  $("messages").replaceChildren();
  $("welcome").hidden = false;
  $("message").value = "";
  $("message").focus();
};
for (const button of document.querySelectorAll(".suggestions button")) {
  button.onclick = () => {
    $("message").value = button.textContent + " for " + ($("code").value || "warehouse ") + " ";
    $("message").focus();
  };
}
$("message").onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
};
$("composer").onsubmit = async event => {
  event.preventDefault();
  const message = $("message").value.trim();
  if (!message || $("send").disabled) return;
  const current = session;
  $("send").disabled = $("clear").disabled = true;
  $("welcome").hidden = true;
  $("message").value = "";
  const reply = element("article", "Thinking…", "busy");
  $("messages").append(element("article", message, "question"), reply);
  $("scroll").scrollTop = $("scroll").scrollHeight;
  try {
    const data = await api("/chat", {message});
    reply.className = "";
    reply.replaceChildren(element("strong", "AI Assistant"));
    markdown(reply, data.response);
  } catch (error) {
    reply.className = "error";
    reply.textContent = failure(error);
    if (session === current && !$("message").value) $("message").value = message;
  } finally {
    if (session === current) {
      $("send").disabled = $("clear").disabled = false;
      reply.scrollIntoView({block: "start"});
    }
  }
};

const pageSize = 10;
const statuses = {
  FINALIZING: "Finalizing", FINALIZATION_FAILED: "Finalization failed",
  PROCESSING: "Processing", PENDING_APPROVAL: "Pending approval",
  APPROVED: "Approved", REJECTED: "Rejected", EXPIRED: "Expired", UNAVAILABLE: "Unavailable"
};
for (const [value, title] of Object.entries(statuses)) {
  $("filter").add(new Option(title, value));
}
const pathFor = id => "/reports/" + encodeURIComponent(id);

function later(fn, ms) {
  const current = session;
  const timer = setTimeout(() => {
    current.timers.delete(timer);
    if (session === current) fn();
  }, ms);
  current.timers.add(timer);
}

function toast(text, type = "success") {
  const item = element("div", text, "toast " + type);
  $("toasts").append(item);
  later(() => item.remove(), 5000);
}

function reportCard(row, pinned) {
  const {report_id: id, warehouse_code, creator_username, sales_days, created_at} = row;
  const status = Object.hasOwn(statuses, row.status) ? row.status : "UNAVAILABLE";
  const pending = session.manager && status === "PENDING_APPROVAL";
  const card = element("div", "", pending ? "card pending" : "card");
  const top = element("div", "", "cardTop");
  top.append(element("b", warehouse_code ?? "Warehouse unavailable"),
    element("span", statuses[status], "badge " + status));
  const meta = element("dl", "", "meta");
  const date = created_at && new Date(created_at).toLocaleString("en-GB", {dateStyle:"medium", timeStyle:"long"});
  for (const [name, value] of [["Created by", creator_username], ["Sales days", sales_days], ["Created", date]]) {
    const pair = element("div");
    pair.append(element("dt", name), element("dd", value ?? "—"));
    meta.append(pair);
  }
  const actions = element("div", "", "actions");
  card.append(top, element("p", id), meta, actions);
  function action(label, handler, cls = "") {
    const button = element("button", label, cls);
    button.dataset.key = [pinned, id, label].join("/");
    button.onclick = handler;
    actions.append(button);
    return button;
  }
  if (pending && !session.submitted.has(id)) {
    action("Approve", () => askDecision(row, true), "primary");
    action("Reject", () => askDecision(row, false), "error");
  }
  if (status === "FINALIZATION_FAILED") card.append(element("p", "Finalization failed. The PDF may still show the pending decision.", "error"));
  if (pending && session.submitted.has(id)) actions.append(element("span", "Decision submitted"));
  for (const preview of [true, false]) {
    const button = action(preview ? "Preview PDF" : "Download PDF", () => fetchPdf(id, preview));
    button.disabled = !!session.fetchingPdf;
  }
  if (pinned) action("Stop tracking", () => {
    session.reports.delete(id);
    renderReports();
  });
  return card;
}

function renderReports() {
  const {rows, offset, reports, more, loading} = session;
  const focus = document.activeElement.dataset.key;
  const filtered = rows.filter(row => !$("filter").value || row.status === $("filter").value);
  $("cards").replaceChildren(...filtered.map(row => reportCard(row, false)));
  if (!filtered.length && !loading) {
    $("cards").append(element("p", rows.length ? "No matching reports on this page." : "No reports on this page."));
  }
  $("pins").hidden = !reports.size;
  $("tracked").replaceChildren(...Array.from(reports.values(), row => reportCard(row, true)));
  $("page").textContent = "Page " + (offset / pageSize + 1);
  $("previous").disabled = !!loading || !offset;
  $("next").disabled = !!loading || !more;
  $("refresh").disabled = !!loading;
  $("refresh").classList.toggle("busy", !!loading);
  if (focus) {
    restoreAction(focus);
  }
}

function recordStatus(row) {
  const {report_id: id, status} = row;
  const previous = session.lastStatus.get(id);
  session.lastStatus.set(id, status);
  if (previous !== status && status === "FINALIZATION_FAILED") {
    toast("PDF finalization failed for " + id, "error");
  } else if (previous && previous !== status && status === "FINALIZING") {
    toast("Finalizing PDF for " + id, "warning");
  }
  if (session.deciding === id && status !== "PENDING_APPROVAL" && !$("confirm").disabled) {
    closeDecision();
    toast("The report is no longer pending approval.", "warning");
  }

  if (["APPROVED", "REJECTED", "EXPIRED", "FINALIZATION_FAILED"].includes(row.status)) session.submitted.delete(row.report_id);
  if (session.reports.has(row.report_id)) {
    session.reports.set(row.report_id, {...session.reports.get(row.report_id), ...row});
  }
}

async function lookup(id, manual = false) {
  const current = session;
  const previous = current.reports.get(id);
  try {
    const row = await api(pathFor(id));
    if (current !== session || (!manual && previous !== current.reports.get(id))) return;
    const listed = current.rows.find(item => item.report_id === id);
    current.reports.set(id, {...previous, ...listed, ...row});
    if (listed) Object.assign(listed, row);
    recordStatus(row);
    if (manual) toast("Tracking report.");
  } catch (error) {
    if (session !== current) return;
    if ([403, 404].includes(error.status)) current.reports.delete(id);
    else if (previous && current.reports.has(id)) previous.status = "UNAVAILABLE";
    if (manual || !current.reports.has(id)) toast(failure(error), "error");
  }
  renderReports();
}

async function refreshReports(offset = session.offset, force = false) {
  const current = session;
  if (current.loading && !force) return;
  const request = current.loading = Symbol();
  $("refresh").classList.add("busy");
  $("refresh").disabled = $("previous").disabled = $("next").disabled = true;
  if (!current.rows.length) $("notice").textContent = "Loading reports…";
  try {
    // One extra row determines whether another page exists without a total count.
    const data = await api("/reports?limit=" + (pageSize + 1) + "&offset=" + offset);
    if (current !== session || request !== current.loading) return;
    current.rows = data.reports.slice(0, pageSize);
    current.more = data.reports.length > pageSize;
    current.offset = offset;
    current.rows.forEach(recordStatus);
    $("notice").textContent = "";
  } catch (error) {
    if (current !== session || request !== current.loading) return;
    if (error.status === 403) current.rows = [];
    const message = failure(error) + (current.rows.length ? " Showing the last loaded page." : "");
    if ($("notice").textContent !== message) toast(message, "error");
    $("notice").textContent = message;
  } finally {
    if (session === current && request === current.loading) {
      current.loading = null;
      renderReports();
      for (const id of current.reports.keys()) {
        if (!current.rows.some(row => row.report_id === id)) lookup(id);
      }
    }
  }
}
$("filter").onchange = renderReports;
$("previous").onclick = () => refreshReports(session.offset - pageSize);
$("next").onclick = () => refreshReports(session.offset + pageSize);
$("refresh").onclick = () => refreshReports();
$("lookup").onsubmit = event => {
  event.preventDefault();
  const id = $("reportId").value.trim();
  if (!/^stock-report-[\w-]+$/.test(id)) return toast("Enter a valid stock-report- ID.", "warning");
  lookup(id, true);
};

// Polling may have replaced the original trigger while a dialog was open.
function restoreAction(key) {
  if (!key) return;
  const match = Array.from(document.querySelectorAll("[data-key]")).find(b => b.dataset.key === key);
  (match && !match.disabled ? match : $("filter")).focus({preventScroll:true});
}
function closeDecision() {
  $("decision").close();
  restoreAction(session?.decisionKey);
  if (session) { session.decisionKey = null; session.deciding = null; }
  $("confirm").onclick = null;
  $("confirm").disabled = $("cancel").disabled = false;
  $("confirm").textContent = "Confirm";
  $("details").textContent = $("decisionTitle").textContent = "";
}
$("cancel").onclick = closeDecision;
$("decision").oncancel = event => {
  event.preventDefault();
  if (!$("confirm").disabled) closeDecision();
};
function askDecision(row, approved) {
  const current = session;
  current.decisionKey = document.activeElement.dataset.key;
  const id = row.report_id;
  current.deciding = id;
  const verb = approved ? "Approve" : "Reject";
  $("decisionTitle").textContent = verb + " stock report?";
  $("details").textContent = "Warehouse: " + row.warehouse_code + "\nReport ID: " + id;
  $("confirm").className = approved ? "primary" : "danger";
  $("confirm").onclick = async () => {
    if ($("confirm").disabled || current !== session) return;
    $("confirm").disabled = $("cancel").disabled = true;
    $("confirm").textContent = "Submitting…";
    try {
      await api(pathFor(id) + "/approval", {approved});
      if (session !== current) return;
      current.submitted.add(id);
      toast(approved ? "Approval submitted." : "Rejection submitted.");
    } catch (error) {
      if (session === current) toast(failure(error), error.status === 409 ? "warning" : "error");
    } finally {
      if (session === current) {
        closeDecision();
        renderReports();
        refreshReports(current.offset, true);
      }
    }
  };
  $("decision").showModal();
}

function release(url) {
  if (session?.urls?.delete(url)) URL.revokeObjectURL(url);
}
function closePreview() {
  $("preview").close();
  restoreAction(session?.previewKey);
  if (session) session.previewKey = null;
  $("pdf").removeAttribute("src");
  release($("save").getAttribute("href"));
  $("save").removeAttribute("href");
  $("save").removeAttribute("download");
  $("filename").textContent = "";
}
$("closePdf").onclick = closePreview;
$("preview").oncancel = event => {
  event.preventDefault();
  closePreview();
};

async function fetchPdf(id, preview) {
  const current = session;
  if (current.fetchingPdf) return;
  const trigger = document.activeElement.dataset.key;
  current.fetchingPdf = true;
  renderReports();
  const progress = element("div", "Loading PDF…", "toast success busy");
  $("toasts").append(progress);
  try {
    const blob = await api(pathFor(id) + "/download");
    if (session !== current || $("reports").hidden) return;
    if (blob.type !== "application/pdf" || !blob.size) return toast("PDF unavailable.", "warning");
    const url = URL.createObjectURL(blob);
    current.urls.add(url);
    const link = preview ? $("save") : element("a");
    link.href = url;
    link.download = id + ".pdf";
    if (preview) {
      current.previewKey = trigger;
      $("filename").textContent = link.download;
      $("pdf").src = url;
      $("preview").showModal();
    } else {
      link.click();
      later(() => release(url), 30000);
    }
  } catch (error) {
    if (session === current) toast(failure(error), [404,409].includes(error.status) ? "warning" : "error");
  } finally {
    progress.remove();
    if (session === current) {
      current.fetchingPdf = false;
      renderReports();
      if (!$("preview").open && document.activeElement === $("filter")) restoreAction(trigger);
    }
  }
}

$("create").onsubmit = async event => {
  event.preventDefault();
  const current = session;
  const warehouse_code = $("code").value.trim();
  const sales_days = Number($("days").value);
  if (!warehouse_code) return;
  const submit = $("create").querySelector("button");
  submit.disabled = true;
  submit.classList.add("busy");

  try {
    const data = await api("/reports", {warehouse_code, sales_days});
    if (current !== session) return;
    current.reports.set(data.report_id, {...data, warehouse_code, sales_days});
    toast("Report requested.");
    renderReports();
    refreshReports(0, true);
  } catch (error) {
    if (current === session) toast(failure(error), "error");
  } finally {
    submit.disabled = false;
    submit.classList.remove("busy");
  }
};
