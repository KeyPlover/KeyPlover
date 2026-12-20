"use strict";
if (window.self !== window.top)
  document.documentElement.classList.add("embedded");
const mark = (i, big = false) =>
  `<span class="mark ${symbol(i)} ${big ? "big" : ""}">${icon(symbol(i))}</span>`;
function list() {
  const items = itemsInView().filter((i) =>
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
  $(".listtop h1").textContent = title();
  let group;
  function heading(i) {
    const next = ordered
      ? Array.from(i.title)[0]?.toUpperCase()
      : new Date(i.updated).toLocaleDateString("en-US", {
          month: "long",
          year: "numeric",
        });
    if (next === group) return "";
    group = next;
    return `<h2 class="group">${esc(next)}</h2>`;
  }
  $(".listbody").innerHTML =
    items
      .map(
        (i) =>
          `${heading(i)}<button aria-pressed="${i.id === selected}" class="item ${i.id === selected ? "selected" : ""}" data-a="item:${esc(i.id)}">${mark(i)}<span><strong>${esc(i.title)}</strong><small>${esc(i.username || i.site || "Login")}</small></span>${i.favorite ? `<span class="gold">${icon("star", 15)}</span>` : ""}</button>`,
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
  return `<div class="detailbar between"><div class="row">${icon("vault", 16)} Personal <span> / </span> ${icon("key", 16)} Login</div>
 <div class="actions">${btn("favorite", "star", i.favorite ? "Remove favorite" : "Add favorite", i.favorite ? "icon gold" : "icon")}<button data-a="editItem" class="border">${icon("edit", 16)} Edit</button></div></div>
 <div class="content"><div class="summary row">${mark(i, true)}<h1>${esc(i.title)}</h1></div>
 <div class="card">${field("Username", i.username, "username")}
 <div class="data between"><div><small>Password</small><div class="value password">••••••••••••</div></div><div class="actions">${btn("reveal", "eye", "Reveal password")}${btn("copy:password", "copy", "Copy password")}</div></div>
 </div>${i.site ? field("Website", i.site, "site") : ""}
 ${i.notes ? `<div class="data"><small>Notes</small><div class="note">${esc(i.notes)}</div></div>` : ""}
 ${i.tag ? `<div class="data"><small>Tag</small><span class="pill">${icon("tag", 13)}${esc(i.tag)}</span></div>` : ""}
 <div class="foot row">${icon("history", 15)} Updated ${time(Date.parse(i.updated) / 1000)}</div></div>`;
}
let items = [],
  view = "vault",
  selected,
  ordered = false,
  query = "",
  timer,
  mask,
  idle,
  account = "",
  generation = 0,
  busy = false;
const symbols = [
  "field",
  "orbit",
  "leaf",
  "layers",
  "sun",
  "relay",
  "wave",
  "star",
];
function symbol(i) {
  const ix = [
    "Fieldwork",
    "Orbit Mail",
    "Evergreen",
    "Studio Layers",
    "Daybreak",
    "Relay",
    "Tidal",
    "Northstar",
  ].indexOf(i.title);
  return symbols[
    ix < 0
      ? Array.from(i.title).reduce((a, c) => a + c.codePointAt(0), 0) %
        symbols.length
      : ix
  ];
}
function generate() {
  const chars =
    "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%_-";
  return Array.from(
    crypto.getRandomValues(new Uint8Array(24)),
    (b) => chars[b % chars.length],
  ).join("");
}
function toast(message) {
  clearTimeout(timer);
  $("#toast").textContent = message;
  timer = setTimeout(() => ($("#toast").textContent = ""), 2600);
}
function title() {
  return view === "vault"
    ? "All items"
    : view === "star"
      ? "Favorites"
      : view === "untagged"
        ? "Untagged"
        : view.slice(4);
}
function itemsInView() {
  return items.filter(
    (i) =>
      view === "vault" ||
      (view === "star"
        ? i.favorite
        : view === "untagged"
          ? !i.tag
          : i.tag === view.slice(4)),
  );
}
function shell() {
  const nav = (v, k, t, n) =>
    `<button data-a="nav" data-view="${esc(v)}" class="${view === v ? "active" : ""} ${k === "tag" ? "navtag" : ""}">${icon(k)}<span class="navtext">${esc(t)}</span><span class="count">${n}</span></button>`;
  const tags = [...new Set(items.map((i) => i.tag).filter(Boolean))].sort();
  const untagged = items.filter((i) => !i.tag).length;
  root.innerHTML = `<div class="shell">
  <header>${vault.preview ? brand : ""}${btn("menu", "menu", "Vault navigation", "mobile icon")}
  <div class="search">${icon("search")}<input type="search" aria-label="Search vault" placeholder="Search personal vault" value="${esc(query)}"><kbd>/</kbd></div>
  <div class="actions">${btn("sync", "refresh", "Refresh items")}<button class="primary" data-a="new" aria-label="New item">${icon("plus")}<span class="newlabel">New item</span></button></div></header>
  <aside><div class="profile"><span class="avatar">${esc(account[0].toUpperCase())}</span><div><strong>Personal vault</strong><small>${esc(account)}</small></div>${btn("menu", "close", "Close menu", "mobile icon")}</div>
  <div class="sidebar-nav">${nav("vault", "vault", "All items", items.length)}${nav("star", "star", "Favorites", items.filter((i) => i.favorite).length)}
  <p class="navlabel">Tags</p>${tags.map((t) => nav("tag:" + t, "tag", t, items.filter((i) => i.tag === t).length)).join("")}
  ${untagged || view === "untagged" ? nav("untagged", "tag", "Untagged", untagged) : ""}</div>
  ${vault.preview ? '<div class="previewLabel"><b>Local preview</b>Synthetic items only. Reload to reset your changes.</div>' : ""}
  <button data-a="lock">${icon("lock")}Lock vault</button></aside>
  <section class="workspace"><div class="split"><section class="list"><div class="listtop between"><h1></h1><button data-a="sort" class="muted" title="Change sort order">${icon("sort", 16)}${ordered ? "A–Z" : "Recent"}</button></div><div class="listbody"></div><div class="item-status">${icon("shield", 15)}${vault.preview ? "Preview in this tab" : "Encrypted in this browser"}</div></section><section class="detail"></section></div></section></div>`;
  list();
}
function resetTimer() {
  clearTimeout(idle);
  if (account) idle = setTimeout(lock, 240000);
}
function lock() {
  document.body.classList.remove("desk");
  generation++;
  clearTimeout(idle);
  clearTimeout(mask);
  vault.lock();
  items = [];
  selected = null;
  view = "vault";
  account = query = "";
  modal.close();
  modal.innerHTML = "";
  $("#toast").textContent = "";
  root.innerHTML = `<div class="login"><form class="loginbox" id="unlock" autocomplete="off">${brand}<h1>Personal vault</h1><p class="muted">${vault.preview ? "Preview closed. Reopen with fresh synthetic items." : "Use your vault email and separate master password."}</p>${vault.preview ? "" : '<label class="fieldlabel" for="email">Vault email</label><input id="email" name="email" type="email" required maxlength="160"><label class="fieldlabel" for="master">Vault master password</label><input id="master" name="master" type="password" required maxlength="256" autocomplete="off">'}<p class="error" role="alert"></p><button class="primary">${icon("lock")} ${vault.preview ? "Restart preview" : "Unlock vault"}</button><small>Isolated lab · Use invented data only</small></form></div>`;
  if (setupOrigin) {
    const back = document.createElement("button");
    back.className = "border";
    back.type = "button";
    back.textContent = "Back to vault creation";
    back.onclick = () => {
      if (!busy) createVaultForm();
    };
    $("#unlock").append(back);
  }
}
async function refresh(run) {
  const next = await vault.read();
  if (run !== generation) return;
  items = next;
  shell();
  resetTimer();
}
function editor(i) {
  const field = (k, label, max, value = i?.[k] || "") =>
    `<label class="fieldlabel" for="${k}">${label}</label><input name="${k}" id="${k}" value="${esc(value)}" maxlength="${max}" ${k === "title" ? "required" : ""}>`;
  modal.innerHTML = `<form id="edit" autocomplete="off"><div class="between"><h2>${i ? "Edit login" : "New login"}</h2><button type="button" class="icon" data-a="cancel" aria-label="Cancel">${icon("close")}</button></div>
 ${field("title", "Name", 100)}${field("username", "Username", 180)}
 <label class="fieldlabel" for="password">Password</label><div class="row"><input id="password" type="password" name="password" autocomplete="new-password" maxlength="256"><button type="button" class="icon" aria-label="Show password" data-a="show">${icon("eye")}</button><button type="button" class="border" data-a="generate">Generate</button></div>
 ${field("site", "Website", 500)}${field("tag", "Tag", 40, i?.tag ?? (view.startsWith("tag:") ? title() : ""))}
 <label class="fieldlabel" for="notes">Notes</label><textarea id="notes" name="notes" maxlength="2000">${esc(i?.notes)}</textarea><small class="hint">Synthetic data only</small><p class="error" role="alert"></p><button class="primary">Save login</button>${i ? '<button type="button" class="danger" data-a="delete">Remove login</button>' : ""}</form>`;
  modal.dataset.id = i?.id || "";
  $("#password").value = i?.password ?? generate();
  modal.showModal();
  $("#title").focus();
}
function conceal() {
  clearTimeout(mask);
  const node = $(".password");
  if (node) {
    node.textContent = "••••••••••••";
    node.classList.remove("reveal");
  }
  if ($("#password")) $("#password").type = "password";
  for (const a of ["reveal", "show"]) {
    const b = $('[data-a="' + a + '"]');
    if (b) {
      b.innerHTML = icon("eye");
      b.title = "Reveal password";
      b.setAttribute("aria-label", b.title);
    }
  }
}
async function save(item, run) {
  const id = await vault.save({ ...item, updated: null });
  if (run !== generation) return;
  selected = id;
  view = "vault";
  query = "";
  modal.close();
  await refresh(run);
  if (run === generation) {
    $(".split").classList.add("viewing");
    toast("Login saved");
  }
}
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  if (busy) return;
  const form = e.target,
    fields = Object.fromEntries(new FormData(form)),
    run = generation;
  busy = true;
  form.querySelector(".primary").disabled = true;
  try {
    if (form.id === "unlock" || form.id === "createVault") {
      if (form.id === "createVault") {
        if (fields.master !== fields.repeat) {
          form.querySelector(".error").textContent =
            "The master passwords don’t match.";
          $("#repeat").focus();
          return;
        }
        form.querySelector(".error").textContent = "";
        form.querySelector(".primary").textContent = "Encrypting your vault…";
        await vault.register(fields.email, fields.master);
        if (run !== generation) return;
        form.dataset.created = "true";
      }
      form.reset();
      await vault.unlock(fields.email, fields.master);
      if (run !== generation) {
        vault.lock();
        return;
      }
      account = fields.email || "Alice";
      document.body.classList.remove("desk");
      await refresh(run);
      if (run === generation && setupOrigin) {
        window.parent.postMessage("kp:vault-ready", setupOrigin);
        setupOrigin = null;
      }
    } else {
      fields.title = fields.title.trim();
      if (!fields.title) throw Error();
      await save(
        { ...items.find((i) => i.id === modal.dataset.id), ...fields },
        run,
      );
    }
  } catch {
    if (run === generation) {
      if (form.id === "createVault") {
        if (form.dataset.created) {
          lock();
          $(".error").textContent = "Vault created. Unlock it to finish setup.";
        } else {
          form.querySelector(".primary").textContent = "Create encrypted vault";
          form.querySelector(".error").textContent =
            "Couldn’t create the vault. If you already registered this email, choose I already have a vault. Otherwise check the address and your session.";
        }
      } else if (form.id === "unlock") {
        lock();
        $(".error").textContent =
          "Unlock failed. Check your lab account and supported encryption settings.";
      } else
        form.querySelector(".error").textContent =
          "Could not save this login. Refresh and retry.";
    }
  } finally {
    busy = false;
    form.querySelector(".primary").disabled = false;
  }
});
modal.addEventListener("close", () => {
  if (!modal.open) modal.innerHTML = "";
});
document.addEventListener("click", async (e) => {
  resetTimer();
  const button = e.target.closest("[data-a]");
  if (!button) {
    $("aside")?.classList.remove("open");
    return;
  }
  const [action, value] = button.dataset.a.split(":"),
    item = items.find(
      (i) => i.id === (modal.open ? modal.dataset.id : selected),
    ),
    run = generation;
  if (action === "lock") return lock();
  if (busy) return;
  try {
    if (action === "menu") return $("aside").classList.toggle("open");
    if (action === "nav") {
      view = button.dataset.view;
      selected = null;
      query = "";
      return shell();
    }
    if (action === "sort") {
      ordered = !ordered;
      return shell();
    }
    if (action === "item") {
      selected = value;
      list();
      $(".split").classList.add("viewing");
      $(".detail").scrollTop = 0;
      return;
    }
    if (action === "back") {
      $(".split").classList.remove("viewing");
      conceal();
      return;
    }
    if (action === "cancel") return modal.close();
    if (action === "new" || action === "editItem") {
      conceal();
      return editor(action === "new" ? null : item);
    }
    if (action === "generate") {
      $("#password").value = generate();
      conceal();
      return;
    }
    if (action === "show" || action === "reveal") {
      const input = $("#password");
      if (
        input
          ? input.type === "text"
          : $(".password").classList.contains("reveal")
      )
        return conceal();
      if (input) input.type = "text";
      else {
        $(".password").textContent = item.password;
        $(".password").classList.add("reveal");
      }
      button.innerHTML = icon("hide");
      button.title = "Hide password";
      button.setAttribute("aria-label", button.title);
      clearTimeout(mask);
      mask = setTimeout(conceal, 12000);
      return;
    }
    if (action === "copy") {
      await navigator.clipboard.writeText(item[value]);
      if (run === generation) toast("Copied to clipboard");
      return;
    }
    busy = true;
    if (action === "favorite") {
      const showing = $(".split").classList.contains("viewing");
      await vault.save({ ...item, favorite: !item.favorite, updated: null });
      await refresh(run);
      if (showing && selected === item.id)
        $(".split")?.classList.add("viewing");
    }
    if (action === "delete") {
      button.textContent = vault.preview
        ? "Confirm remove from preview"
        : "Confirm move to trash";
      button.dataset.a = "confirmDelete";
      return;
    }
    if (action === "confirmDelete") {
      await vault.remove(item);
      if (run !== generation) return;
      modal.close();
      await refresh(run);
    }
    if (action === "sync") {
      await refresh(run);
      if (run === generation) toast("Items refreshed");
    }
  } catch {
    if (run === generation) {
      if (modal.open)
        modal.querySelector(".error").textContent =
          "Action failed. Refresh and retry.";
      else toast("Action unavailable. Refresh and retry.");
    }
  } finally {
    busy = false;
  }
});
document.addEventListener("input", (e) => {
  resetTimer();
  if (e.target.type === "search") {
    query = e.target.value;
    $(".split").classList.remove("viewing");
    list();
  }
});
document.addEventListener("keydown", (e) => {
  resetTimer();
  if (!account || modal.open) return;
  if (e.key === "/" && e.target.type !== "search") {
    e.preventDefault();
    $(".search input").focus();
  }
  if (e.key === "Escape") {
    $("aside")?.classList.remove("open");
    conceal();
    $(".split").classList.remove("viewing");
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden) conceal();
});
window.addEventListener("pagehide", lock);
let setupOrigin = null;
lock();
if (
  !vault.preview &&
  window.parent !== window &&
  location.hash.startsWith("#create=")
) {
  const origin = decodeURIComponent(location.hash.slice(8));
  history.replaceState(null, "", location.pathname);
  if (origin.startsWith("https://") && new URL(origin).origin === origin) {
    setupOrigin = origin;
    createVaultForm();
  }
}
if (vault.preview) $("#unlock").requestSubmit();
