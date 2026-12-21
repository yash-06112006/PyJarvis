// Chat page: sends the message to the server and shows the replies.

const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const chatLog = document.getElementById("chat-log");

// Adds one speech bubble. textContent is used (not innerHTML) so text can never run as code.
function addBubble(text, classes) {
  const bubble = document.createElement("div");
  bubble.className = "bubble " + classes;
  bubble.textContent = text;
  chatLog.appendChild(bubble);
  chatLog.scrollTop = chatLog.scrollHeight;
  return bubble;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();  // stop the page from reloading

  const message = input.value.trim();
  if (!message) return;

  addBubble(message, "user");
  input.value = "";
  input.disabled = true;
  const thinking = addBubble("Thinking...", "bot thinking");

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message }),
    });
    const data = await response.json();
    thinking.remove();

    if (!response.ok) {
      addBubble(data.error || "Something went wrong.", "bot error");
    } else {
      data.replies.forEach((reply) => addBubble(reply, "bot"));
    }
  } catch (error) {
    thinking.remove();
    addBubble("I cannot reach the server. Is PyJarvis still running?", "bot error");
  } finally {
    input.disabled = false;
    input.focus();
  }
});