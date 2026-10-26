// Checks for new messages every 4 seconds while a chat is open,
// so replies appear without reloading the page.
(function () {
  const log = document.getElementById("chat-log");
  if (!log) return;

  const baseUrl = log.dataset.sinceUrl.replace(/\/0$/, "/");
  let lastId = Number(log.dataset.lastId);

  function addMessage(m) {
    document.getElementById("chat-empty")?.remove();
    const row = document.createElement("div");
    row.className = "msg " + (m.mine ? "mine" : "theirs");
    const body = document.createElement("div");
    body.className = "msg-body";
    body.textContent = m.body; // textContent, never innerHTML, so nobody can inject code
    const time = document.createElement("small");
    time.className = "muted";
    time.textContent = m.time;
    row.append(body, time);
    log.append(row);
  }

  async function check() {
    try {
      const res = await fetch(baseUrl + lastId, { headers: { Accept: "application/json" } });
      if (!res.ok) return;
      const fresh = await res.json();
      fresh.forEach(addMessage);
      if (fresh.length) {
        lastId = fresh[fresh.length - 1].id;
        log.scrollTop = log.scrollHeight;
      }
    } catch (e) {
      // Offline for a moment: just try again next time.
    }
  }

  log.scrollTop = log.scrollHeight;
  setInterval(check, 4000);

  // Enter sends, Shift+Enter makes a new line.
  const box = document.querySelector(".chat-form textarea");
  box?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (box.value.trim()) box.form.submit();
    }
  });
})();
