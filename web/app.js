"use strict";
const $ = (s) => document.querySelector(s),
  root = $("#app"),
  modal = $("#dialog");
const paths = {
  vault: "M4 3h16v18H4z M8 3v18 M12 11h4m-2-2v4",
  star: "m12 2 3.1 6.4 7 1-5.1 5 1.2 7-6.2-3.3-6.2 3.3 1.2-7-5.1-5 7-1z",
  folder: "M2 6a2 2 0 0 1 2-2h6l2 3h8a2 2 0 0 1 2 2v10H2z",
  users:
    "M15 20v-2a6 6 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7m1 3q4 1 4 6",
  history: "M3 11a9 9 0 1 1 2 7M3 4v7h6m3-4v6l4 2",
  device: "M3 4h18v13H3z M8 21h8m-4-4v4",
  lock: "M5 10h14v11H5z M8 10V7a4 4 0 1 1 8 0v3m-4 4v3",
  search: "M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0m-2 6 5 5",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M6 18 18 6",
  menu: "M3 6h18M3 12h18M3 18h18",
  copy: "M9 9h12v12H9z M15 5V3H3v12h2",
  eye: "M2 12Q12 -3 22 12Q12 27 2 12Z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  hide: "M3 3l18 18M3 11q0 2 3 4t9 3M9 6q8-2 13 6l-2 3",
  edit: "M5 15 17 3l4 4L9 19l-5 1z M14 6l4 4",
  sort: "M8 4v16l-4-4M16 20V4l4 4",
  back: "M20 12H4m7-7-7 7 7 7",
  refresh: "M20 10a8 8 0 1 0-1 7M20 4v6h-6",
  field: "M4 18V8l7-4v10zM13 20V10l7-4v10z",
  orbit: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M3 19C-2 12 19 0 21 5S6 24 3 19Z",
  leaf: "M4 17C1 7 13 6 20 3c1 13-4 19-14 16m-3 2L15 10",
  layers: "m2 8 10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1",
  relay: "m3 13 6-7 5 5 7-7m0 7-7 7-5-5-6 7",
  wave: "M2 9q5-6 10 0t10 0M2 15q5-6 10 0t10 0",
  key: "M13 9a5 5 0 1 0 3 5l5-5-4-4-3 3z",
  shield: "M12 2 3 6v6q1 7 9 10 8-3 9-10V6z M8 12l3 3 5-6",
  tag: "M3 3h9l9 9-9 9-9-9zM8 8h.1",
};
const icon = (k, n = 18) =>
  `<svg width="${n}" height="${n}" viewBox="0 0 24 24" fill="${k === "field" ? "currentColor" : "none"}" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
const brand = `<div class="brand"><svg width="35" height="35" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="12" fill="#8fe5be"/><path d="M5 11Q12 13 18 19Q20 9 28 11L35 15L29 16Q27 29 11 30L15 24Z" fill="#123d3d"/><circle cx="25" cy="14.5" r="1.3" fill="white"/><path d="M10 17L22 22L15 25Z" fill="#f3bf5b"/></svg>KeyPlover</div>`;
const esc = (v) =>
  String(v ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const cap = (s) => s[0].toUpperCase() + s.slice(1);
const time = (s) =>
  new Date(s * 1000).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
const btn = (a, k, title, cls = "icon") =>
  `<button class="${cls}" data-a="${a}" title="${title}" aria-label="${title}">${icon(k)}</button>`;
const mark = (i, big = false) =>
  `<span class="mark ${i.icon} ${big ? "big" : ""}">${icon(i.icon)}</span>`;
let data,
  view = "vault",
  selected,
  query = "",
  ordered = false,
  viewing = false,
  timer,
  hideTimer,
  epoch = 0;
function toast(message) {
  clearTimeout(timer);
  $("#toast").textContent = message;
  timer = setTimeout(() => ($("#toast").textContent = ""), 2900);
}
async function api(action, body = {}) {
  const run = epoch;
  const response = await fetch("/api/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...body, session: data?.sid }),
  });
  const value = await response.json();
  if (run !== epoch) throw Error("Session changed");
  if (response.status === 401) {
    signedOut();
    throw Error("Sign in to continue");
  }
  if (value.error === "Vault locked" && data) {
    forgetVault();
    shell();
  }
  if (!response.ok) throw Error(value.error || "Request unavailable");
  return value;
}
let unlocked = false,
  vaultTimer,
  vaultEpoch = 0;
function forgetVault() {
  vaultEpoch++;
  clearTimeout(vaultTimer);
  unlocked = false;
  selected = null;
  viewing = false;
  query = "";
  modal.close();
  modal.innerHTML = "";
  if (data) data.items = [];
}
function signedOut() {
  forgetVault();
  epoch++;
  data = null;
  query = "";
  selected = null;
  view = "vault";
  viewing = false;
  ordered = false;
  modal.close();
  modal.innerHTML = "";
  $("#toast").textContent = "";
  root.innerHTML = `<div class="login"><form id="login" class="loginbox" autocomplete="off">${brand}<h1>Sign in to KeyPlover</h1><p class="muted">Enter your lab account, generated password and code from the separate MFA custodian.</p>
 ${input("name", "Account", "", 24)}${input("password", "Password", "", 128, "password")}
 <label class="fieldlabel" for="code">Authenticator code</label><input id="code" name="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" placeholder="6-digit code" required autocomplete="off">
 <p class="error" role="alert"></p><button class="primary">${icon("lock")} Sign in</button><div class="foot row">${icon("shield", 15)} Isolated lab · Synthetic data only</div></form></div>`;
}
function input(name, label, value, max, type = "text") {
  return `<label class="fieldlabel" for="${name}">${label}</label><input id="${name}" name="${name}" type="${type}" maxlength="${max}" value="${esc(value)}" ${["title", "name", "password"].includes(name) ? "required" : ""}>`;
}
const nav = (key, label, count = "") =>
  `<button data-a="nav:${key}" class="${view === key ? "active" : ""}">${icon(key)}${label}<span class="count">${count}</span></button>`;
function shell() {
  if (!data) return;
  const personal = ["vault", "star"].includes(view),
    vault = personal && unlocked;
  root.innerHTML = `<div class="shell"><aside><div class="between">${brand}${btn("menu", "close", "Close menu", "mobile icon")}</div>
 <div><p class="navlabel">Personal</p>${nav("vault", unlocked ? "All items" : "Personal vault", unlocked ? data.items.length : "")}${unlocked ? nav("star", "Favorites", data.items.filter((i) => i.favorite).length) + nav("lock", "Lock personal vault") : ""}
 <p class="navlabel">Workspace</p>${nav("folder", "Projects")}${data.members ? nav("users", "Team") : ""}${data.audit ? nav("history", "Audit log") : ""}
 <p class="navlabel">Security</p>${nav("device", "Sessions")}</div>
 <div class="profile"><span class="avatar">${cap(data.name[0])}</span><div><strong>${cap(data.name)}</strong><small>${cap(data.team)}</small></div>${btn("logout", "lock", "Sign out")}</div></aside>
 <section class="workspace"><header>${btn("menu", "menu", "Menu", "mobile icon")}
 ${vault ? `<div class="search">${icon("search")}<input type="search" aria-label="Search vault" placeholder="Search vault" value="${esc(query)}"><kbd>/</kbd></div>${btn("sync", "refresh", "Sync Vaultwarden")}<button class="primary" data-a="new" aria-label="New item">${icon("plus")}<span class="newlabel">New item</span></button>` : `<div class="inline muted">${icon("shield")} Isolated workspace</div>${btn("refresh", "refresh", "Refresh", "border")}`}</header>
 ${vault ? `<div class="split ${viewing ? "viewing" : ""}"><section class="list"><div class="listtop between"><h1>${view === "star" ? "Favorites" : "All items"}</h1><button data-a="sort" class="muted">${icon("sort", 16)}${ordered ? "A–Z" : "Recent"}</button></div><div class="listbody"></div></section><section class="detail"></section></div>` : `<div class="page"><div class="content">${page()}</div></div>`}
 </section></div>`;
  if (vault) list();
}
function list() {
  const items = data.items.filter(
    (i) =>
      (view !== "star" || i.favorite) &&
      [i.title, i.username, i.tag, i.site]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  items.sort((a, b) =>
    ordered
      ? a.title.localeCompare(b.title)
      : Date.parse(b.updated) - Date.parse(a.updated),
  );
  const current = items.find((i) => i.id === selected) || items[0];
  selected = current?.id;
  $(".listbody").innerHTML =
    items
      .map(
        (i) =>
          `<button class="item ${i.id === selected ? "selected" : ""}" data-a="item:${i.id}">${mark(i)}<span><strong>${esc(i.title)}</strong><small>${esc(i.username || i.site || "Login")}</small></span>${i.favorite ? `<span class="gold">${icon("star", 15)}</span>` : ""}</button>`,
      )
      .join("") ||
    '<p class="empty">No matching items. Use New item to add a login.</p>';
  $(".detail").innerHTML =
    btn("back", "back", "Back to items", "back") +
    (current
      ? detail(current)
      : '<p class="empty">Select a login to see its details.</p>');
}
function detail(i) {
  const field = (title, value, action) =>
    `<div class="data between"><div><small>${title}</small><div class="value">${esc(value || "—")}</div></div>${value ? btn("copy:" + action, "copy", "Copy " + title.toLowerCase()) : ""}</div>`;
  return `<div class="content"><div class="summary between"><div class="row">${mark(i, true)}<div><h1>${esc(i.title)}</h1><p class="muted">Login · Vaultwarden</p></div></div>
 <div class="actions">${btn("favorite", "star", i.favorite ? "Remove favorite" : "Add favorite", i.favorite ? "icon gold" : "icon")}<button data-a="editItem" class="border">${icon("edit", 16)} Edit</button></div></div>
 <div class="card">${field("Username", i.username, "username")}
 <div class="data between"><div><small>Password</small><div class="value password">••••••••••••</div></div><div class="actions">${btn("reveal", "eye", "Reveal password")}${btn("copy:password", "copy", "Copy password")}</div></div>
 ${field("Website", i.site, "site")}</div>
 <p class="eyebrow">Notes</p><div class="card note">${esc(i.notes || "No notes yet")}</div>
 ${i.tag ? `<p class="eyebrow">Tags</p><span class="pill">${icon("tag", 13)}${esc(i.tag)}</span>` : ""}
 <div class="foot row">${icon("history", 15)} Updated ${time(Date.parse(i.updated) / 1000)}</div></div>`;
}
const actionButton = (action, label, cls = "border") =>
  `<button class="${cls}" data-a="${action}">${label}</button>`;
function page() {
  if (view === "vault" || view === "star")
    return `<form class="card unlock" id="unlock"><span class="mark big key">${icon("lock")}</span><p class="eyebrow">Vaultwarden · Personal</p><h1>Your vault is locked</h1><p class="muted">Enter a one-time grant for <strong>${data.name}</strong> from the personal vault console. Your workspace stays available while the vault is locked.</p><label class="fieldlabel" for="grant">Personal unlock grant</label><input id="grant" name="grant" type="password" maxlength="32" autocomplete="off" required><p class="error" role="alert"></p><button class="primary">Unlock personal vault</button></form>`;

  const p = data.project,
    can = (a) => data.permissions.includes(a);
  const heading = (h, t) => `<h1>${h}</h1><p class="muted">${t}</p>`;
  const row = (head, desc, tail) =>
    `<div class="data between"><div><strong>${esc(head)}</strong><small>${esc(desc)}</small></div>${tail}</div>`;
  if (view === "device")
    return (
      heading(
        "Sessions",
        "Your signed-in browsers. Sessions expire after 5 minutes idle or 30 minutes total.",
      ) +
      '<div class="card">' +
      data.sessions
        .map((s) =>
          row(
            s.id === data.sid ? "This browser" : "Browser · " + s.id.slice(-5),
            "Started " + time(s.started) + " · Last active " + time(s.seen),
            actionButton("end:" + s.id, "Sign out", "border danger"),
          ),
        )
        .join("") +
      '</div><p class="eyebrow">Account security</p><div class="card">' +
      row(
        "Authenticator",
        "Required on every sign-in",
        '<span class="pill">Enabled</span>',
      ) +
      "</div><br>" +
      (data.sessions.length > 1
        ? actionButton("others", "Sign out other sessions")
        : "")
    );
  if (view === "users")
    return (
      heading("Team", "Membership and access to this workspace.") +
      '<div class="card">' +
      data.members
        .map((m) =>
          row(
            cap(m.member),
            cap(m.team),
            m.revoked
              ? '<span class="muted">Revoked</span>'
              : can("revoke") && m.team !== "admins"
                ? actionButton("revoke:" + m.member, "Revoke", "border danger")
                : '<span class="pill">Active</span>',
          ),
        )
        .join("") +
      "</div>"
    );
  if (view === "history")
    return (
      heading(
        "Audit log",
        "Workspace decisions and account activity, newest first.",
      ) +
      '<div class="card">' +
      [...data.audit]
        .reverse()
        .map((e) =>
          row(
            "#" + e.sequence + " · " + cap(e.actor) + " · " + e.action,
            time(e.utc_seconds) +
              (e.revision ? " · Revision " + e.revision : "") +
              (e.subject ? " · " + e.subject : ""),
            `<span class="${e.result === "allowed" ? "pill" : "danger"}">${cap(e.result)}</span>`,
          ),
        )
        .join("") +
      "</div>"
    );
  let controls = "";
  if (can("edit")) controls += actionButton("editProject", "Edit preview");
  if (p.author === data.name && p.status === "draft")
    controls += actionButton("submit", "Submit for review", "primary");
  if (can("review")) {
    if (p.approvals.includes(data.name))
      controls += actionButton("withdraw", "Withdraw vote");
    else if (p.status === "pending")
      controls += p.reviewed.includes(data.name)
        ? actionButton("request-changes", "Request changes") +
          actionButton("approve", "Approve", "primary")
        : actionButton("review", "Mark reviewed", "primary");
  }
  if (can("policy"))
    controls += actionButton(
      "policy",
      "Require " +
        (3 - p.required) +
        " approval" +
        (p.required === 1 ? "s" : ""),
    );
  return (
    heading("Projects", "Configuration and approval status") +
    `<div class="card">${row("Demo · Development", "Revision " + p.revision + " · " + cap(p.author), '<span class="pill">' + cap(p.status) + "</span>")}${row("Approvals", p.approvals.join(", ") || "No votes yet", p.approvals.length + " of " + p.required)}
 ${
   p.fields
     ? Object.entries(p.fields)
         .map(([k, v]) => row(k, v, ""))
         .join("") + row("Resolved message", p.message, "")
     : ""
 }</div><br><div class="row wrap">${controls}</div>`
  );
}
function openForm(project, isNew) {
  const i = isNew ? {} : data.items.find((x) => x.id === selected),
    p = data.project;
  modal.innerHTML = `<form id="${project ? "projectForm" : "itemForm"}"><div class="between"><h2>${project ? "Edit preview" : isNew ? "New login" : "Edit login"}</h2><button type="button" class="icon" data-a="close" aria-label="Close">${icon("close")}</button></div>
 ${project ? ["LABEL", "SUFFIX"].map((k) => input(k, k, p.fields[k], 100)).join("") : input("title", "Name", i.title, 60) + input("username", "Username", i.username, 100) + input("site", "Website", i.site, 100) + input("tag", "Tag", i.tag, 24) + `<label class="fieldlabel" for="notes">Notes</label><textarea id="notes" name="notes" maxlength="500">${esc(i.notes)}</textarea>${isNew ? "<small>A synthetic password will be generated.</small>" : ""}`}
 ${!project && !isNew ? '<div class="between item-tools"><button type="button" class="border" data-a="rotate">Generate new password</button><button type="button" class="danger" data-a="delete">Delete</button></div>' : ""}
 <p class="error" role="alert"></p><button class="primary">Save changes</button></form>`;
  modal.dataset.id = isNew ? "" : selected;
  modal.showModal();
}
async function change(action, body = {}) {
  const personal = [
    "unlock",
    "lock",
    "save",
    "rotate",
    "delete",
    "sync",
    "favorite",
  ].includes(action);
  const started = vaultEpoch;
  const result = await api(action, body);
  if (personal) {
    if (started !== vaultEpoch) return;
    if (action === "lock") {
      forgetVault();
      view = "vault";
    } else {
      unlocked = true;
      data.items = result.items;
      clearTimeout(vaultTimer);
      vaultTimer = setTimeout(() => {
        if (unlocked) {
          forgetVault();
          shell();
          api("lock").catch(() => {});
        }
      }, 295000);
    }
  } else if (!result.name) {
    signedOut();
    return;
  }
  if (!personal) data = { ...result, items: data?.items || [] };
  if (result.selected) {
    selected = result.selected;
    viewing = true;
    query = "";
    view = "vault";
  }
  shell();
}
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    fields = Object.fromEntries(new FormData(form));
  const submit = form.querySelector(".primary");
  submit.disabled = true;
  try {
    if (form.id === "unlock") {
      submit.textContent = "Opening Vaultwarden…";
      await change("unlock", fields);
    } else if (form.id === "login") {
      await api("login", fields);
      await change("state");
    } else {
      if (form.id === "projectForm")
        await change("edit", { revision: data.project.revision, fields });
      else
        await change("save", {
          id: modal.dataset.id || null,
          ...fields,
        });
      modal.close();
      toast("Changes saved");
    }
  } catch (err) {
    form.querySelector(".error").textContent = err.message;
    if (form.id === "login") form.reset();
  } finally {
    if (form.id === "unlock") {
      submit.textContent = "Unlock personal vault";
      form.reset();
    }
    submit.disabled = false;
  }
});
document.addEventListener("input", (e) => {
  if (e.target.type === "search") {
    query = e.target.value;
    viewing = false;
    $(".split").classList.remove("viewing");
    list();
  }
});
document.addEventListener("keydown", (e) => {
  if (
    e.key === "/" &&
    !modal.open &&
    $("input[type=search]") &&
    e.target.tagName !== "INPUT"
  ) {
    e.preventDefault();
    $("input[type=search]").focus();
  }
});
function hide() {
  const el = $(".password.reveal");
  if (el) {
    el.textContent = "••••••••••••";
    el.classList.remove("reveal");
    $("[data-a=reveal]").outerHTML = btn("reveal", "eye", "Reveal password");
  }
}
document.addEventListener("visibilitychange", () => {
  if (document.hidden) hide();
  else if (data)
    api("check").catch(() => {
      if (data) signedOut();
    });
});
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-a]");
  if (!button) {
    $("aside")?.classList.remove("open");
    return;
  }
  const [a, v] = button.dataset.a.split(":"),
    id = selected;
  try {
    if (a === "menu") return $("aside").classList.toggle("open");
    if (a === "close") return modal.close();
    if (a === "sync") {
      await change("sync");
      toast("Vault synchronized");
      return;
    }
    if (a === "nav" && v === "lock") {
      forgetVault();
      view = "vault";
      shell();
      await api("lock");
      return;
    }
    if (a === "nav") {
      const leavingPersonal =
        !["vault", "star"].includes(v) && ["vault", "star"].includes(view);
      if (leavingPersonal) {
        forgetVault();
        shell();
        try {
          await api("lock");
        } catch (error) {
          if (!data) return;
          toast("Vault unavailable. Personal view cleared.");
        }
      }
      view = v;
      query = "";
      viewing = false;
      await change("state");
      return;
    }
    if (a === "item") {
      selected = v;
      viewing = true;
      $(".split").classList.add("viewing");
      list();
      return;
    }
    if (a === "back") {
      viewing = false;
      $(".split").classList.remove("viewing");
      return;
    }
    if (a === "sort") {
      ordered = !ordered;
      shell();
      return;
    }
    if (a === "new" || a === "editItem" || a === "editProject")
      return openForm(a === "editProject", a === "new");
    if (a === "copy" || a === "reveal") {
      if (a === "reveal" && $(".password.reveal")) return hide();
      const text =
        a === "reveal" || v === "password"
          ? (await api("reveal", { id })).password
          : data.items.find((i) => i.id === id)[v];
      if (selected !== id || !button.isConnected || document.hidden) return;
      if (a === "copy") {
        await navigator.clipboard.writeText(text);
        toast("Copied to clipboard");
        return;
      }
      $(".password").textContent = text;
      $(".password").classList.add("reveal");
      button.outerHTML = btn("reveal", "hide", "Hide password");
      clearTimeout(hideTimer);
      hideTimer = setTimeout(hide, 12000);
      return;
    }
    if (a === "rotate" || a === "delete") {
      if (
        !confirm(
          a === "rotate"
            ? "Replace this synthetic password? Unsaved edits will be discarded."
            : "Delete this synthetic login?",
        )
      )
        return;
      await change(a, { id: modal.dataset.id });
      modal.close();
      toast(a === "rotate" ? "New password generated" : "Login deleted");
      return;
    }
    if (a === "refresh") {
      await change("state");
      toast("Up to date");
      return;
    }
    if (a === "favorite") return await change(a, { id });
    if (a === "logout") {
      hide();
      await change(a);
      return;
    }
    if (a === "end") return await change(a, { id: v });
    if (
      a === "others" &&
      !confirm("Sign out all other browsers for this account?")
    )
      return;
    if (a === "revoke") {
      if (confirm("Revoke access for " + v + " and close all their sessions?"))
        await change(a, { member: v });
      return;
    }
    if (a === "policy")
      return await change(a, { required: 3 - data.project.required });
    await change(a, { revision: data.project.revision });
  } catch (err) {
    toast(err.message);
  }
});
setInterval(async () => {
  if (data)
    try {
      await api("check");
    } catch {
      if (data) signedOut();
    }
}, 10000);
change("state").catch(() => {
  if (!$("#login")) signedOut();
  $("#toast").textContent = "";
});
