document.addEventListener("DOMContentLoaded", () => {
    const recordButton = document.getElementById('recordButton');
    const sendButton = document.getElementById('sendButton');
    const textArea = document.getElementById('textArea');
    const chatArea = document.getElementById('chatArea');
    const loader = document.getElementById("loader");
    const statusText = document.getElementById("statusText");
    const emptyState = chatArea.querySelector(".empty-state");

    let mediaRecorder;
    let audioChunks = [];

    function setBusy(isBusy) {
        loader.style.display = isBusy ? "block" : "none";
        sendButton.disabled = isBusy;
        textArea.disabled = isBusy;
        if (!isRecording()) {
            recordButton.disabled = isBusy;
        }
    }

    function setStatus(message, isError = false) {
        statusText.textContent = message;
        statusText.classList.toggle("error", isError);
    }

    function isRecording() {
        return mediaRecorder && mediaRecorder.state === "recording";
    }

    async function apiRequest(path, options) {
        const response = await fetch(path, options);
        const payload = await response.json().catch(() => ({}));
        if (!response.ok) {
            throw new Error(payload.detail || "Request failed.");
        }
        return payload;
    }

    async function startRecording() {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            setStatus("Recording in progress...");
            mediaRecorder.ondataavailable = (event) => {
                audioChunks.push(event.data);
            };
            mediaRecorder.onstop = async () => {
                const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
                audioChunks = [];
                if (!audioBlob.size) {
                    setStatus("No audio was captured.", true);
                    return;
                }
                try {
                    setBusy(true);
                    setStatus("Transcribing audio...");
                    const response = await audioToText(audioBlob);
                    textArea.value = response.transcript;
                    setStatus("Transcription complete.");
                } catch (error) {
                    console.error(error);
                    setStatus(error.message || "Audio transcription failed.", true);
                } finally {
                    setBusy(false);
                }
                stream.getTracks().forEach((track) => track.stop());
            };
            mediaRecorder.start();
        } catch (error) {
            console.error("Error accessing microphone:", error);
            setStatus("Microphone access is required to record audio.", true);
        }
    }

    async function stopRecording() {
        if (isRecording()) {
            mediaRecorder.stop();
            recordButton.disabled = true;
            setStatus("Processing recording...");
        }
    }

    async function audioToText(audioBlob) {
        const formData = new FormData();
        formData.append("file", audioBlob, "recorded_audio.webm");
        return apiRequest("/audio-text", {
            method: "POST",
            body: formData,
        });
    }

    async function chat(userMessage) {
        return apiRequest("/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ query: userMessage })
        });
    }

    function displayMessage(sender, message) {
        if (emptyState) {
            emptyState.remove();
        }
        const messageElement = document.createElement("div");
        messageElement.classList.add("message");
        const label = document.createElement("strong");
        label.textContent = `${sender}:`;
        const content = document.createElement("span");
        content.textContent = message;
        messageElement.append(label, content);
        chatArea.appendChild(messageElement);
        chatArea.scrollTop = chatArea.scrollHeight;
    }

    recordButton.addEventListener("click", () => {
        if (recordButton.textContent === "🎤 Record") {
            startRecording();
            recordButton.textContent = "Stop Recording";
            recordButton.classList.add("stop");
        } else {
            stopRecording();
            recordButton.textContent = "🎤 Record";
            recordButton.classList.remove("stop");
        }
    });

    sendButton.addEventListener("click", async () => {
        const userMessage = textArea.value.trim();
        if (!userMessage) {
            setStatus("Please enter a message before sending.", true);
            return;
        }
        displayMessage("You", userMessage);
        textArea.value = "";
        try {
            setBusy(true);
            setStatus("Generating reply...");
            const response = await chat(userMessage);
            displayMessage("Chat-Bot", response.reply);
            setStatus("Reply received.");
        } catch (error) {
            console.error(error);
            setStatus(error.message || "Chat request failed.", true);
        } finally {
            setBusy(false);
        }
    });

    textArea.addEventListener("keydown", async (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            sendButton.click();
        }
    });
});