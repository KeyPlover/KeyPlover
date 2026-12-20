"use strict";
(async () => {
  const [ticket, route] = location.hash.slice(1).split(".");
  history.replaceState(null, "", "/gate");
  const res = await fetch("/redeem", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ticket }),
  });
  if (!res.ok) throw Error();
  location.replace(route === "login" ? "/kp/index.html" : "/#/register");
})().catch(
  () =>
    (document.body.textContent = "Close this view and open the vault again."),
);
