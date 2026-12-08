(() => {
    "use strict";
    const message = document.querySelector(".stop-message");
    let request = 0;
    async function stopOutput() {
        const id = ++request;
        message.textContent = "Stopping output…";
        try {
            const response = await fetch("/stop", {
                method: "POST", headers: {"Content-Type": "application/json"}, body: "{}",
            });
            const result = await response.json();
            if (id === request) message.textContent = result.message;
        } catch {
            if (id === request) message.textContent = "Could not reach the engine.";
        }
    }
    document.querySelector(".stop-engine").addEventListener("click", stopOutput);
})();
