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
  const { workspace } = await res.json();
  location.replace(
    "/kp/index.html" +
      (route === "login" ? "" : "#create=" + encodeURIComponent(workspace)),
  );
})().catch(
  () =>
    (document.body.textContent = "Close this view and open the vault again."),
);
