(() => {
    "use strict";
    const message = document.querySelector(".stop-message");
    let request = 0;
    async function control(action) {
        const id = ++request;
        message.textContent = action === "stop" ? "Sending Stop…" : "Resuming…";
        try {
            const response = await fetch("/" + action, {
                method: "POST", headers: {"Content-Type": "application/json"}, body: "{}",
            });
            const result = await response.json();
            if (id === request) message.textContent = result.message;
        } catch {
            if (id === request) message.textContent = "Could not reach the engine.";
        }
    }
    document.querySelector(".stop-engine").addEventListener("click", () => control("stop"));
    document.querySelector(".resume-engine").addEventListener("click", () => control("resume"));
})();
