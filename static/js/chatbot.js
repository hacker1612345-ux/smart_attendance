document.addEventListener("DOMContentLoaded", function () {
    const fab = document.getElementById("chatbotFab");
    const win = document.getElementById("chatbotWindow");
    const body = document.getElementById("chatbotBody");
    const input = document.getElementById("chatbotInput");
    const sendBtn = document.getElementById("chatbotSend");
    const suggestionsBar = document.getElementById("chatbotSuggestions");
    const clearBtn = document.getElementById("chatbotClear");
    const minBtn = document.getElementById("chatbotMinimize");
    const maxBtn = document.getElementById("chatbotMaximize");
    const closeBtn = document.getElementById("chatbotClose");

    if (!fab || !win) return;

    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";
    const STORAGE_KEY = "smartattend_ai_history_v1";

    let welcomeText =
        "Hello! I am SmartAttend AI. I can help you understand attendance statistics, explain dashboard charts, check attendance percentages, find low-attendance students, and guide you through the application. How can I help you today?";

    function getTimeStr() {
        return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    }

    function saveHistory(messages) {
        try {
            sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-40)));
        } catch (e) {}
    }

    function loadHistory() {
        try {
            const raw = sessionStorage.getItem(STORAGE_KEY);
            return raw ? JSON.parse(raw) : [];
        } catch (e) {
            return [];
        }
    }

    let chatHistory = loadHistory();

    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function formatMessageHtml(text) {
        let safe = escapeHtml(text);
        // Highlight inline `code`
        safe = safe.replace(/`([^`]+)`/g, '<span class="chat-code">$1</span>');
        // Highlight Student IDs (e.g. STU2025001) and Roll Numbers
        safe = safe.replace(/\b(STU\d+|[A-Z]{2,4}\d{2,4})\b/g, '<span class="chat-code">$1</span>');
        // Bold percentages
        safe = safe.replace(/(\b\d+(?:\.\d+)?%)/g, '<strong class="chat-heading">$1</strong>');
        // Bold section titles at line start
        safe = safe.replace(
            /(^|\n)(Student Details:[^\n]*|Attendance Summary:|Subject-wise Breakdown:|Key Observations:|Suggested Next Step:|Attendance Percentage Formula:|Eligibility Rules:|Login &amp; Profile Details:|Security &amp; Privacy Features:|Technology Stack &amp; Database:)/g,
            '$1<strong class="chat-heading">$2</strong>'
        );
        // Color-code eligibility & status words
        safe = safe.replace(/\b(Eligible|Present)\b/g, '<span class="chat-status-eligible">$1</span>');
        safe = safe.replace(/\b(Low Attendance|Leave)\b/g, '<span class="chat-status-low">$1</span>');
        safe = safe.replace(/\b(Critical Attendance|Absent)\b/g, '<span class="chat-status-critical">$1</span>');
        return safe;
    }

    function appendMessage(role, text, timeStr = getTimeStr(), persist = true) {
        const div = document.createElement("div");
        div.className = `chat-msg ${role === "user" ? "chat-msg-user" : "chat-msg-ai"}`;

        const contentEl = document.createElement("div");
        contentEl.className = "chat-msg-content";
        contentEl.innerHTML = formatMessageHtml(text);
        div.appendChild(contentEl);

        const timeEl = document.createElement("span");
        timeEl.className = "chat-time";
        timeEl.textContent = timeStr;
        div.appendChild(timeEl);

        body.appendChild(div);
        body.scrollTop = body.scrollHeight;

        if (persist) {
            chatHistory.push({ role, text, timeStr });
            saveHistory(chatHistory);
        }
    }

    function showTyping() {
        removeTyping();
        const typing = document.createElement("div");
        typing.id = "chatbotTyping";
        typing.className = "typing-indicator";
        typing.innerHTML = '<span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>';
        body.appendChild(typing);
        body.scrollTop = body.scrollHeight;
    }

    function removeTyping() {
        const existing = document.getElementById("chatbotTyping");
        if (existing) existing.remove();
    }

    function renderInitialChat() {
        body.innerHTML = "";
        if (chatHistory.length === 0) {
            appendMessage("ai", welcomeText, getTimeStr(), true);
        } else {
            chatHistory.forEach((m) => appendMessage(m.role, m.text, m.timeStr, false));
        }
    }

    async function loadSuggestions() {
        try {
            const res = await fetch("/api/chat/suggestions");
            if (!res.ok) return;
            const data = await res.json();
            if (data.welcome_message) {
                welcomeText = data.welcome_message;
            }
            if (Array.isArray(data.suggestions)) {
                suggestionsBar.innerHTML = "";
                data.suggestions.forEach((q) => {
                    const btn = document.createElement("button");
                    btn.type = "button";
                    btn.className = "chatbot-suggestion-btn";
                    btn.textContent = q;
                    btn.addEventListener("click", () => sendMessage(q));
                    suggestionsBar.appendChild(btn);
                });
            }
        } catch (e) {}
    }

    async function sendMessage(textOverride = null) {
        const text = (textOverride !== null ? textOverride : input.value).trim();
        if (!text) return;

        if (textOverride === null) input.value = "";
        win.classList.add("open");
        win.classList.remove("minimized");
        appendMessage("user", text);
        showTyping();

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({ message: text }),
            });
            removeTyping();
            if (!res.ok) {
                appendMessage("ai", "Sorry, I encountered an error processing your request. Please try again.");
                return;
            }
            const data = await res.json();
            appendMessage("ai", data.reply || "No response received.");
        } catch (e) {
            removeTyping();
            appendMessage("ai", "Network error: unable to reach SmartAttend AI right now.");
        }
    }

    window.explainDashboardChart = async function (chartId, chartLabel) {
        win.classList.add("open");
        win.classList.remove("minimized");
        appendMessage("user", `Explain This Chart: ${chartLabel}`);
        showTyping();

        try {
            const res = await fetch("/api/chat/explain-chart", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({ chart_id: chartId }),
            });
            removeTyping();
            if (!res.ok) {
                appendMessage("ai", "Could not retrieve chart explanation right now.");
                return;
            }
            const data = await res.json();
            let reply = `${data.title}\n${data.explanation}`;
            if (Array.isArray(data.highlights) && data.highlights.length > 0) {
                reply += "\n\nKey Observations:\n• " + data.highlights.join("\n• ");
            }
            if (data.next_step) {
                reply += `\n\nSuggested Next Step: ${data.next_step}`;
            }
            appendMessage("ai", reply);
        } catch (e) {
            removeTyping();
            appendMessage("ai", "Network error while explaining the chart.");
        }
    };

    fab.addEventListener("click", () => {
        win.classList.toggle("open");
        win.classList.remove("minimized");
        if (win.classList.contains("open")) {
            input.focus();
            body.scrollTop = body.scrollHeight;
        }
    });

    closeBtn.addEventListener("click", () => win.classList.remove("open"));
    minBtn.addEventListener("click", () => win.classList.toggle("minimized"));
    maxBtn.addEventListener("click", () => {
        win.classList.remove("minimized");
        win.classList.toggle("maximized");
    });

    clearBtn.addEventListener("click", () => {
        chatHistory = [];
        saveHistory(chatHistory);
        renderInitialChat();
    });

    sendBtn.addEventListener("click", () => sendMessage());
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
            e.preventDefault();
            sendMessage();
        }
    });

    renderInitialChat();
    loadSuggestions();
});
