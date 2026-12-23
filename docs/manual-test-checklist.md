# Manual test checklist

The automatic tests (`python -m pytest`) cover the logic. This list covers what needs a real
microphone, speakers, a window or a browser. Run it before a release or a demo video.

Tick each box. If something fails, check `logs/pyjarvis.log`.

## Desktop app (`python main.py`)

### Start and stop
- [ ] The chat window opens and shows "Please say the passcode..."
- [ ] Saying the passcode gives "Access granted"
- [ ] Staying silent three times gives "Voice mode is off" and typing still works
- [ ] Typing `close` says "Goodbye!", closes the window and frees the terminal
- [ ] Closing the window with the X frees the terminal straight away
- [ ] Saying "Jarvis, close" closes the window

### Voice commands (after the passcode)
- [ ] "Jarvis, what time is it?" and "what is the date?"
- [ ] "Jarvis, open Notepad", "open Chrome", "open WhatsApp"
- [ ] "Jarvis, open YouTube" asks what to watch and opens the search
- [ ] "Jarvis, search Google" asks what to search and opens the results
- [ ] "Jarvis, take a screenshot" saves a file in the Screenshots folder
- [ ] "Jarvis, add note buy milk", then "show my notes", then "delete note 1"
- [ ] "Jarvis, add todo finish report", then "show my tasks", then "complete task 1"
- [ ] "Jarvis, remind me in 1 minute to drink water" is spoken about a minute later
- [ ] "Jarvis, set a timer for 30 seconds" says the timer is up
- [ ] "Jarvis, what is the weather" and "tell me the news" and "tell me a joke"
- [ ] "Jarvis, wikipedia Albert Einstein"
- [ ] "Jarvis, explain gravity" gets a short plain answer from the AI
- [ ] The AI remembers: "my favourite colour is blue", then "what is my favourite colour?"
- [ ] "Jarvis, forget our conversation" clears that memory

### Typing in the chat window
- [ ] The same commands work when typed in the bottom box
- [ ] Everything Jarvis says also appears in the chat window
- [ ] Ask for a long answer, then press **Stop speaking**, **Esc**, or type `stop`: the voice stops
- [ ] `mute` makes Jarvis silent but still shows text, `unmute` brings the voice back

### When things go wrong
- [ ] Wi-Fi off: AI question gives "Sorry, I couldn't get an answer from the AI..."
- [ ] Wi-Fi off: weather gives "I can't reach the internet right now."
- [ ] Microphone unplugged: "I can't use the microphone, so voice mode is off", typing still works
- [ ] After a failure, `logs/pyjarvis.log` contains an ERROR line with the details

## Website (`python app.py`, then http://127.0.0.1:5000)

### Pages
- [ ] Home shows a greeting, three counters, the weather card and the headlines card
- [ ] The counters link to their pages
- [ ] Notes: add, delete, and a note with `<b>hi</b>` is shown as plain text
- [ ] To-dos: add, Done (moves to Completed), delete
- [ ] Reminders: add one for 1 or 2 minutes ahead, then a pop-up appears on any page when it is due
- [ ] Settings: change the assistant name, save, and the name in the top bar changes
- [ ] Settings: type 500 in "Messages the AI remembers" and a red message appears
- [ ] Clear chat memory works

### Chat page
- [ ] The idea buttons (Weather, News, Joke, My tasks, Who are you?) send and reply
- [ ] The microphone button listens, shows the words, and sends them (Chrome or Edge)
- [ ] With "Read replies aloud" on, replies are read; Stop speaking cuts them off
- [ ] The switch is still on after reloading the page
- [ ] `open whatsapp` answers "That command only works in the desktop app."
- [ ] A note added in the chat shows on the Notes page and in the desktop app

### Phone-size screen
- [ ] The menu collapses into a button
- [ ] Forms and lists stay readable without sideways scrolling

## Data shared between the desktop app and the website
- [ ] A note added by voice appears on the Notes page
- [ ] A task finished on the website no longer appears in "show my tasks"
