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
let data,
  view = ["folder", "device", "history", "users"].includes(
    location.hash.slice(1),
  )
    ? location.hash.slice(1)
    : "vault",
  timer,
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
  if (!response.ok) throw Error(value.error || "Request unavailable");
  return value;
}
function closeVault(next = "vault") {
  $("#personal").remove();
  history.replaceState(null, "", next === "vault" ? "/" : "/#" + next);
  location.reload();
}
function signedOut() {
  if ($("#personal")) return closeVault();
  epoch++;
  data = null;
  view = "vault";
  modal.close();
  modal.innerHTML = "";
  $("#toast").textContent = "";
  root.innerHTML = `<div class="login"><form id="login" class="loginbox" autocomplete="off">${brand}<h1>Sign in to KeyPlover</h1>
  <p class="muted">Use your synthetic workspace credentials.</p>
  ${input("name", "Account", "", 24)}${input("password", "Password", "", 128, "password")}
  <label class="fieldlabel" for="method">Verification method</label>
  <select name="method" id="method"><option value="totp">Authenticator code</option><option value="signin">Security key</option><option value="recover">Replace a lost security key</option><option value="reset">Reset a forgotten password</option></select>
  <div id="factor"></div><p class="error" role="alert"></p><button class="primary">Sign in</button>
  <div class="foot row">${icon("shield", 15)} Isolated lab · Synthetic data only</div></form></div>`;
  $("#method").onchange = () => {
    const method = $("#method").value;
    const reset = method === "reset";
    $("#password").disabled = reset;
    $("#password").hidden = reset;
    $('label[for="password"]').hidden = reset;
    $("#factor").innerHTML = reset
      ? '<label class="fieldlabel" for="code">One-time recovery code</label><input id="code" name="code" type="password" maxlength="64" required><label class="fieldlabel" for="newPassword">New password · 16 characters minimum</label><input id="newPassword" name="newPassword" type="password" minlength="16" maxlength="128" required><small>Verify with your registered key. All sessions will end.</small>'
      : method === "totp"
        ? '<label class="fieldlabel" for="code">Authenticator code</label><input id="code" name="code" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required>'
        : method === "recover"
          ? '<label class="fieldlabel" for="code">One-time recovery code</label><input id="code" name="code" type="password" maxlength="64" required><small>Connect a replacement key. This signs out every session and retires ALL previous keys. If you have a spare, sign in with it instead.</small>'
          : '<p class="muted">Connect your security key and follow the browser prompt.</p>';
    $("#login button").textContent = reset
      ? "Reset with security key"
      : method === "recover"
        ? "Register replacement key"
        : "Sign in";
  };
  $("#method").onchange();
}
function input(name, label, value, max, type = "text") {
  return `<label class="fieldlabel" for="${name}">${label}</label><input id="${name}" name="${name}" type="${type}" maxlength="${max}" value="${esc(value)}" ${["title", "name", "password"].includes(name) ? "required" : ""}>`;
}
const nav = (key, label, count = "") =>
  `<button data-a="nav:${key}" class="${view === key ? "active" : ""}">${icon(key)}${label}<span class="count">${count}</span></button>`;
function openVault(route) {
  if (!("credentialless" in HTMLIFrameElement.prototype))
    throw Error("Use Chromium with isolated frame support.");
  $(".shell").classList.add("focused");
  $(".workspace").innerHTML =
    `<header><div class="row">${btn("menu", "menu", "Menu", "icon")}${brand}<span class="vaultLabel">Personal vault</span></div><button class="border" data-a="closeVault">${icon("lock")} Close vault</button></header><iframe id="personal" credentialless referrerpolicy="no-referrer" title="Personal Vaultwarden vault" sandbox="allow-scripts allow-same-origin allow-forms" src="https://127.0.0.1:8443/#/${route}"></iframe>`;
}
function shell() {
  if (!data) return;
  if (
    (view === "history" && !data.audit) ||
    (view === "users" && !data.members)
  )
    view = "vault";
  root.innerHTML = `<div class="shell"><aside><div class="between">${brand}${btn("menu", "close", "Close menu", "mobile icon")}</div>
 <div><p class="navlabel">Personal</p>${nav("vault", "Personal vault")}
 <p class="navlabel">Workspace</p>${nav("folder", "Projects")}${data.members ? nav("users", "Team") : ""}${data.audit ? nav("history", "Audit log") : ""}
 <p class="navlabel">Security</p>${nav("device", "Sessions")}</div>
 <div class="profile"><span class="avatar">${cap(data.name[0])}</span><div><strong>${cap(data.name)}</strong><small>${cap(data.team)}</small></div>${btn("logout", "lock", "Sign out")}</div></aside>
 <section class="workspace"><header>${btn("menu", "menu", "Menu", "mobile icon")}
 <div class="inline muted">${icon("shield")} Isolated workspace</div>${btn("refresh", "refresh", "Refresh", "border")}</header>
 <div class="page"><div class="content">${page()}</div></div>
 </section></div>`;
}
const actionButton = (action, label, cls = "border") =>
  `<button class="${cls}" data-a="${action}">${label}</button>`;
function page() {
  if (view === "vault")
    return `<div class="card unlock"><span class="mark big key">${icon("key")}</span><p class="eyebrow">Personal · Vaultwarden</p><h1>Your personal vault</h1><p class="muted">Your browser encrypts each login inside the isolated Vaultwarden view. Use a separate, invented master password.</p><div class="row wrap"><button class="primary" data-a="openVault">Open vault ${icon("key", 16)}</button><button class="border" data-a="registerVault">Create test vault</button></div><p class="foot">Closing the vault ends this view. Vault activity won’t extend the five-minute workspace timer.</p></div>`;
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
        data.keys.length ? "Security key" : "Authenticator code",
        data.keys.length
          ? "Required with your password. Keep the recovery code offline."
          : "Switch to a device-bound security key with user verification.",
        data.keys.length
          ? '<span class="pill">Required</span>'
          : actionButton("enroll", "Add security key", "primary"),
      ) +
      data.keys
        .map((k) =>
          row(
            "Key · " + k.id.slice(-6),
            (data.sessions.find((s) => s.id === data.sid).key_slot === k.id
              ? "Used for this session · "
              : "") +
              "Added " +
              time(k.created),
            data.keys.length > 1
              ? actionButton("remove:" + k.id, "Remove", "border danger")
              : "<small>Only key</small>",
          ),
        )
        .join("") +
      "</div><br>" +
      (data.keys.length
        ? `<div class="row wrap">${data.keys.length < data.keyLimit ? actionButton("add", "Add spare key", "primary") : ""}${actionButton("rotate", "Replace recovery code")}</div><p class="muted key-note">Key changes sign out every browser and issue a new recovery code.</p>`
        : "") +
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
function openForm(enroll, purpose = "enroll", target = "") {
  const title = {
    enroll: "Add security key",
    add: "Add spare key",
    remove: "Remove key · " + target.slice(-6),
    rotate: "Replace recovery code",
  }[purpose];
  const instructions = {
    enroll:
      "Connect a test key with user verification. This replaces code sign-in. Verify the key again after registration.",
    add: "Verify with a registered key first. Then connect a different key and verify it twice.",
    remove:
      "Verify with another registered key. The selected key will stop working.",
    rotate:
      "Verify with a registered key. The previous recovery code will stop working.",
  }[purpose];
  modal.innerHTML = `<form autocomplete="off" id="${enroll ? "enroll" : "projectForm"}"><div class="between"><h2>${enroll ? title : "Edit preview"}</h2><button type="button" class="icon" data-a="close" aria-label="Close">${icon("close")}</button></div>
  ${enroll ? `<p>${instructions} All sessions will end. Save your new recovery code.</p>` + input("password", "Confirm password", "", 128, "password") : ["LABEL", "SUFFIX"].map((k) => input(k, k, data.project.fields[k], 100)).join("")}
  <p class="error" role="alert"></p><button class="primary">${enroll ? "Continue" : "Save changes"}</button></form>`;
  modal.dataset.purpose = purpose;
  modal.dataset.target = target;
  modal.showModal();
}
async function change(action, body = {}) {
  const result = await api(action, body);
  if (!result.name) return signedOut();
  data = result;
  shell();
}
async function keyFlow(purpose, fields) {
  const run = epoch;
  const { newPassword, ...proof } = fields;
  let result = await api("key-begin", { ...proof, purpose });
  while (result.ticket) {
    const { ticket, publicKey, stage } = result;
    if (purpose === "add" && stage === "register") {
      const button = $("#enroll .primary");
      button.textContent = "Register spare key";
      button.type = "button";
      button.disabled = false;
      $("#enroll p").textContent =
        "Disconnect the first key and connect the spare. Continue within 60 seconds.";
      await new Promise((resolve, reject) => {
        const cancel = () => reject(Error("Canceled"));
        modal.addEventListener("close", cancel, { once: true });
        button.onclick = (event) => {
          event.preventDefault();
          modal.removeEventListener("close", cancel);
          button.onclick = null;
          button.disabled = true;
          resolve();
        };
      });
      button.type = "submit";
    }
    if (stage === "confirm") {
      const notice = $("#enroll p") || $("#factor");
      notice.textContent =
        "Verify the new key once more to finish registration.";
    }
    const credential =
      stage === "register"
        ? await navigator.credentials.create({
            publicKey:
              PublicKeyCredential.parseCreationOptionsFromJSON(publicKey),
          })
        : await navigator.credentials.get({
            publicKey:
              PublicKeyCredential.parseRequestOptionsFromJSON(publicKey),
          });
    if (
      run !== epoch ||
      (["enroll", "add", "remove", "rotate"].includes(purpose) && !modal.open)
    )
      return;
    result = await api("key-finish", {
      ticket,
      newPassword,
      credential: credential.toJSON(),
    });
  }
  if (!result.recovery) return change("state");
  signedOut();
  root.innerHTML = `<div class="login"><div class="loginbox">${brand}<h1>Save your recovery code</h1><p class="muted">This view closes in two minutes. Keep this single-use code offline, separate from your password. Use it with your password to replace a lost key, or with your key to reset a password. It cannot unlock Vaultwarden.</p><code id="recovery"></code><button class="primary" data-a="done">I saved my code</button></div></div>`;
  const display = $("#recovery");
  display.textContent = result.recovery;
  setTimeout(() => {
    if (display.isConnected) signedOut();
  }, 120000);
}
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    fields = Object.fromEntries(new FormData(form)),
    submit = form.querySelector(".primary");
  submit.disabled = true;
  try {
    if (form.id === "login") {
      if (fields.method === "totp") {
        await api("login", fields);
        await change("state");
      } else await keyFlow(fields.method, fields);
    } else if (form.id === "enroll")
      await keyFlow(modal.dataset.purpose, {
        ...fields,
        name: data.name,
        target: modal.dataset.target,
      });
    else {
      await change("edit", { revision: data.project.revision, fields });
      modal.close();
      toast("Changes saved");
    }
  } catch (err) {
    if (!form.isConnected) return;
    if (form.id === "login") $("#method").onchange();
    form.querySelector(".error").textContent =
      err.name === "NotAllowedError"
        ? "Key request canceled or timed out."
        : err.message;
    for (const field of form.querySelectorAll("input[type=password],#code"))
      field.value = "";
  } finally {
    submit.disabled = false;
  }
});
modal.addEventListener("close", () => {
  if (!modal.open) modal.innerHTML = "";
});
window.addEventListener("pagehide", () => {
  $("#personal")?.remove();
  if ($("#recovery")) signedOut();
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
document.addEventListener("visibilitychange", () => {
  if (data && !document.hidden)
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
  const [a, v] = button.dataset.a.split(":");
  try {
    if (a === "done") {
      signedOut();
      $("#method").value = "signin";
      $("#method").onchange();
      return;
    }
    if (a === "openVault" || a === "registerVault") {
      const current = await api("state");
      if (
        !data ||
        current.sid !== data.sid ||
        view !== "vault" ||
        $("#personal")
      )
        return;
      return openVault(a === "openVault" ? "login" : "register");
    }
    if (a === "closeVault") return closeVault();
    if (a === "nav" && $("#personal")) return closeVault(v);
    if (a === "menu") return $("aside").classList.toggle("open");
    if (a === "close") return modal.close();
    if (["enroll", "add", "remove", "rotate"].includes(a))
      return openForm(true, a, v);
    if (a === "editProject") return openForm(false);
    if (a === "nav") {
      view = v;
      return await change("state");
    }
    if (a === "refresh") {
      await change("state");
      toast("Up to date");
      return;
    }

    if (a === "logout") {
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
