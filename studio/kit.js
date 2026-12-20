"use strict";
// Render a separate print-only document. Never clone the enrollment form.
function emergencyKit(name, hardware) {
  const page = document.createElement("article");
  page.className = "paper-kit";
  const line = (label) => `<div class="write-in">${label}</div>`;
  page.innerHTML = `<header>${brand}<span>PRIVATE &nbsp; / &nbsp; STORE OFFLINE</span></header>
   <h1>Emergency kit</h1><p>Keep this page in a safe place. Use a pen to complete the blank fields.</p>
   <h2>01 &nbsp; Workspace</h2>
   <dl><dt>Sign-in address</dt><dd>${esc(location.origin)}</dd><dt>Account</dt><dd>${esc(name)}</dd><dt>Verification</dt><dd>${hardware ? "Security key" : "Authenticator app"}</dd></dl>
   ${line("Where to find your workspace password")}
   <h2>02 &nbsp; Second factor</h2>
   ${
     hardware
       ? `<p>Use your current recovery code with your password to replace a lost key, or with a registered key to reset your password. A new code invalidates the old one.</p>${line("Current single-use recovery code or storage location")}${line("Spare security key location")}`
       : `<p>To restore your authenticator, manually enter the original setup key into a trusted authenticator app. You still need your workspace password. A six-digit code expires and cannot restore access.</p>${line("Authenticator setup key or secure backup location")}${line("Backup device or authenticator name")}`
   }
   <h2>03 &nbsp; Personal vault</h2>
   <p>Your vault uses a separate master password. Workspace recovery cannot decrypt it.</p>
   ${line("Vault email")}${line("Where to find your vault master password")}
   <footer>Prepared ${new Date().toISOString().slice(0, 10)} &nbsp; / &nbsp; Replace after account or MFA changes. Store passwords separately.</footer>`;
  document.body.append(page);
  document.body.classList.add("printing-kit");
  try {
    window.print();
  } finally {
    document.body.classList.remove("printing-kit");
    page.remove();
  }
}
