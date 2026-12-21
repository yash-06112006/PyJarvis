// Shared by every page: the security token for POST requests and the reminder pop-ups.

const csrfToken = document.querySelector('meta[name="csrf-token"]').content;

// Sends JSON to the server, with the security token attached.
function postJson(url, body) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrfToken },
    body: JSON.stringify(body || {}),
  });
}

// ---------- Reminder pop-ups ----------

const shownReminders = new Set();  // so one reminder never pops up twice

function showReminderToast(reminder) {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.setAttribute("role", "alert");

  const header = document.createElement("div");
  header.className = "toast-header";
  const title = document.createElement("strong");
  title.className = "me-auto";
  title.textContent = "Reminder";
  const close = document.createElement("button");
  close.type = "button";
  close.className = "btn-close";
  close.setAttribute("data-bs-dismiss", "toast");
  close.setAttribute("aria-label", "Close");
  header.append(title, close);

  const body = document.createElement("div");
  body.className = "toast-body";
  body.textContent = reminder.message;  // textContent keeps the text harmless

  toast.append(header, body);
  document.getElementById("toast-area").appendChild(toast);
  new bootstrap.Toast(toast, { autohide: false }).show();
}

async function checkDueReminders() {
  try {
    const response = await fetch("/api/reminders/due");
    if (!response.ok) return;
    const data = await response.json();
    for (const reminder of data.reminders) {
      if (shownReminders.has(reminder.id)) continue;
      shownReminders.add(reminder.id);
      showReminderToast(reminder);
      await postJson("/api/reminders/" + reminder.id + "/done");
    }
  } catch (error) {
    // The server is off or offline: just try again next time.
  }
}

checkDueReminders();
setInterval(checkDueReminders, 15000);  // every 15 seconds