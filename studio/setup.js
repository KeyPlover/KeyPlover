"use strict";
function setupHeader(step) {
  const steps = ["Account", "Security", "Ready"];
  return `<div class="setup-heading">${brand}<span>${icon("shield", 15)} Test workspace</span></div>
 <ol class="setup-track" aria-label="Setup progress">${steps.map((label, i) => `<li ${i + 1 === step ? 'aria-current="step"' : ""} class="${i + 1 < step ? "complete" : ""}"><span>${i + 1 < step ? "✓" : i + 1}</span>${label}</li>`).join("")}</ol>`;
}

function setupField(name, label, type, hint = "", max = 128) {
  return `<div class="setup-field"><label for="${name}">${label}</label>
 <input id="${name}" name="${name}" type="${type}" required maxlength="${max}" autocapitalize="none" spellcheck="false" autocomplete="off" aria-describedby="${name}-hint ${name}-error">
 <div class="setup-hint" id="${name}-hint">${hint}</div><div role="alert" class="field-error" id="${name}-error"></div></div>`;
}

function validateAccount(form, field) {
  const control = form.elements.namedItem(field);
  const value = control.value;
  let error = "";
  if (field === "name") {
    const name = value.trim();
    if (!/^[A-Za-z]/.test(name))
      error = "Start your account name with a letter.";
    else if (!/^[A-Za-z0-9_]+$/.test(name))
      error = "Use letters A–Z, numbers and underscores only.";
    else if (name.length < 2 || name.length > 24)
      error = "Use 2 to 24 characters for your account name.";
    else if (["bootstrap", "unknown"].includes(name.toLowerCase()))
      error = "This account name is reserved. Choose another.";
  } else if (field === "password" && value.length < 16)
    error = "Use at least 16 characters for your password.";
  else if (field === "confirm" && value !== form.elements.password.value)
    error = "The passwords don’t match. Re-enter your password.";
  else if (field === "invite" && !value.trim())
    error = "Enter your invitation code.";
  control.setAttribute("aria-invalid", String(!!error));
  form.querySelector("#" + field + "-error").textContent = error;
  return !error;
}
window.studio = {
  authorize() {
    const origin = "http://127.0.0.1:18768";
    return new Promise((resolve, reject) => {
      const popup = window.open(
        origin + "/",
        "_blank",
        "popup,width=430,height=230",
      );
      if (!popup)
        return reject(
          Error("Allow the setup window for this site and try again."),
        );
      function finish(grant) {
        window.removeEventListener("message", receive);
        clearTimeout(timeout);
        popup.close();
        if (typeof grant === "string" && /^[A-Za-z0-9_-]{43}$/.test(grant))
          resolve(grant);
        else
          reject(
            Error(
              "Verification failed. Use the browser on the computer that installed KeyPlover, then try again.",
            ),
          );
      }
      function receive(event) {
        if (event.origin !== origin || event.source !== popup) return;
        if (event.data === "ready") popup.postMessage("authorize", origin);
        else finish(event.data?.grant);
      }
      const timeout = setTimeout(() => finish(null), 15000);
      window.addEventListener("message", receive);
    });
  },
  async start() {
    const { first } = await api("welcome");
    if (!$("#login")) return;
    if (first) return this.join(true);
    const el = document.createElement("button");
    el.type = "button";
    el.className = "border";
    el.textContent = "Join with an invitation";
    el.onclick = () => this.join(false);
    $("#login .primary").after(el);
  },
  join(first) {
    document.title = first ? "Set up KeyPlover" : "Join KeyPlover";
    root.innerHTML = `<div class="login"><form class="loginbox onboarding" autocomplete="off" novalidate>
    ${setupHeader(1)}
    <h1>${first ? "Create your owner account" : "Join the workspace"}</h1>
    <p class="setup-intro">${first ? "Choose a name and password for this test workspace." : "Use your invitation to set up a test account."}</p>
    ${first ? "" : setupField("invite", "Invitation code", "password", "", 64)}
    ${setupField("name", "Account name", "text", "Start with a letter. Use 2–24 letters, numbers or underscores.", 24)}
    ${setupField("password", "Workspace password", "password", "At least 16 characters. Use a unique test password.")}
    ${setupField("confirm", "Confirm password", "password")}
    <p class="error" role="alert"></p>
    <button class="primary">Set up authenticator ${icon("back", 16)}</button>
    ${first ? '<p class="verify-note">A brief pop-up will verify this computer.</p>' : '<button type="button" class="border">Back to sign in</button>'}</form></div>`;
    const form = $("form");
    if (!first) form.querySelector(".border").onclick = () => location.reload();
    for (const field of form.querySelectorAll("input")) {
      field.onblur = () => {
        if (field.value) validateAccount(form, field.name);
      };
      field.oninput = () => {
        form.querySelector(".error").textContent = "";
        if (field.getAttribute("aria-invalid") === "true")
          validateAccount(form, field.name);
        if (field.name === "password" && form.elements.confirm.value)
          validateAccount(form, "confirm");
      };
    }
    this.submit(form, async (fields) => {
      const bad = Object.keys(fields).find(
        (field) => !validateAccount(form, field),
      );
      if (bad) {
        form.elements.namedItem(bad).focus();
        return;
      }
      delete fields.confirm;
      fields.name = fields.name.trim().toLowerCase();
      if (first) fields.invite = await this.authorize();
      const { secret, ticket, qr } = await api("prepare", fields);
      delete fields.password;
      delete fields.invite;
      root.innerHTML = `<div class="login"><form class="loginbox onboarding" autocomplete="off">${setupHeader(2)}<h1>Connect an authenticator</h1>
    <p class="muted">Scan this code in your test authenticator. Save the entry and verify within 10 minutes.</p>
    <img width="196" height="196" alt="Authenticator QR code" src="${qr}">
    <details><summary>Enter a setup key manually</summary><code id="recovery">${esc(secret)}</code></details>
    <button class="border kit-button" type="button" id="printBackup">Print emergency kit / Save PDF</button>
    <p class="setup-help">To back up your authenticator, write the manual setup key on the printed sheet now. It won’t be shown again. The PDF leaves secrets blank.</p>
    <label class="fieldlabel" for="code">Six-digit code</label><input id="code" name="code" required inputmode="numeric" pattern="[0-9]{6}" maxlength="6">
    <p class="error" role="alert"></p><button class="primary">Verify and sign in</button></form></div>`;
      $("#printBackup").onclick = () => emergencyKit(fields.name, false);
      this.submit($("form"), async ({ code }) => {
        await api("finish", { ticket, code });
        history.replaceState(null, "", "/");
        document.title = "Workspace ready · KeyPlover";
        root.innerHTML = `<div class="login"><div class="loginbox onboarding">${setupHeader(3)}<h1>Your workspace is ready</h1><p class="muted">Your authenticator is connected. Next, create a personal vault with a separate synthetic email and master password.</p>
        <button class="primary" id="continueSetup">Continue to personal vault</button>
        <button class="border kit-button" id="printKit">Print emergency kit / Save PDF</button>
        <p class="setup-help">You can print another copy from Sessions. Passwords and authenticator keys are never included.</p></div></div>`;
        $("#printKit").onclick = () => emergencyKit(fields.name, false);
        $("#continueSetup").onclick = () => location.reload();
      });
    });
  },
  submit(form, callback) {
    form.onsubmit = async (e) => {
      e.preventDefault();
      e.stopPropagation();
      const button = form.querySelector(".primary");
      if (button.disabled) return;
      button.disabled = true;
      try {
        await callback(Object.fromEntries(new FormData(form)));
      } catch (err) {
        if (
          form.classList.contains("onboarding") &&
          form.elements.name &&
          err.message === "Account name already in use."
        ) {
          form.elements.name.setAttribute("aria-invalid", "true");
          form.querySelector("#name-error").textContent = err.message;
          form.elements.name.focus();
        } else form.querySelector(".error").textContent = err.message;
      } finally {
        button.disabled = false;
      }
    };
  },
  form(action) {
    const creating = action === "create";
    modal.innerHTML = `<form autocomplete="off"><div class="between"><h2>${creating ? "Create project" : "Invite a member"}</h2><button class="icon" data-a="close" type="button" aria-label="Close">${icon("close")}</button></div>
  ${creating ? input("title", "Project name", "", 60) + input("LABEL", "Preview label", "", 100) + input("SUFFIX", "Preview suffix", "", 100) : '<label class="fieldlabel" for="method">Role</label><select name="role" id="method"><option value="editors">Editor</option><option value="reviewers">Reviewer</option><option value="auditors">Auditor</option><option value="operators">Operator</option><option value="admins">Administrator</option></select>'}
  <p class="error" role="alert"></p><button class="primary">${creating ? "Create draft" : "Create invitation"}</button></form>`;
    modal.showModal();
    this.submit(modal.querySelector("form"), async (fields) => {
      const result = await api(action, fields);
      if (creating) {
        modal.close();
        await change("state");
        return;
      }
      modal.innerHTML = `<h2>One-time invitation</h2><p>Use this code within 30 minutes. Open a separate browser profile and choose Join with an invitation.</p><code id="recovery">${esc(result.invite)}</code><button class="border" data-a="close">Done</button>`;
    });
  },
};
