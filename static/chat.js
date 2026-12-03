const sidebar = document.getElementById("sidebar");
const toggleSidebarBtn = document.getElementById("toggleSidebarBtn");
const newConversationBtn = document.getElementById("newConversationBtn");
const agentCards = document.querySelectorAll(".agent-card");
const refreshHistoryBtn = document.getElementById("refreshHistoryBtn");
const conversationsList = document.getElementById("conversationsList");
const activeAgentTitle = document.getElementById("activeAgentTitle");
const conversationBadge = document.getElementById("conversationBadge");
const downloadTxtBtn = document.getElementById("downloadTxtBtn");
const chatMessages = document.getElementById("chatMessages");
const welcomeHero = document.getElementById("welcomeHero");
const fullChatForm = document.getElementById("fullChatForm");
const chatInput = document.getElementById("chatInput");
const chatSendBtn = document.getElementById("chatSendBtn");
const suggestionChips = document.querySelectorAll(".suggestion-chip");

const AGENT_LABELS = {
    agente1: "Agente 1: Portafolio y Operaciones (CODAINI)",
    agente2: "Agente 2: Soporte Técnico TI (CODAINI)",
};

const CODAINI_SVG = `
<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
    <path d="M12 2L20 6.5V17.5L12 22L4 17.5V6.5L12 2Z" stroke="currentColor" stroke-width="2" />
    <path d="M15.5 9.2C14.6 8.3 13.4 7.8 12 7.8C9.6 7.8 7.8 9.6 7.8 12C7.8 14.4 9.6 16.2 12 16.2C13.4 16.2 14.6 15.7 15.5 14.8" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
</svg>`;

let activeAgent = "agente1";

const agentConversations = {
    agente1: null,
    agente2: null,
};

const agentMessages = {
    agente1: [],
    agente2: [],
};

function setActiveAgent(agentKey) {
    if (!AGENT_LABELS[agentKey]) return;
    activeAgent = agentKey;
    agentCards.forEach((card) => {
        const isSelected = card.dataset.agent === agentKey;
        card.classList.toggle("active", isSelected);
        card.setAttribute("aria-checked", isSelected ? "true" : "false");
    });
}

// Leer ?agent=agente2 si viene desde el portal corporativo
const params = new URLSearchParams(window.location.search);
const initialAgent = params.get("agent");
if (initialAgent && AGENT_LABELS[initialAgent]) {
    setActiveAgent(initialAgent);
}

function updateHeaderInfo() {
    activeAgentTitle.textContent = AGENT_LABELS[activeAgent];
    const convId = agentConversations[activeAgent];
    conversationBadge.textContent = convId ? `ID: ${convId}` : "Sesión nueva";
}

function createAssistantRow(text, latencia, isError = false) {
    const row = document.createElement("div");
    row.className = `msg-row ${isError ? "error" : "assistant"}`;

    const avatar = document.createElement("div");
    avatar.className = "msg-avatar";
    avatar.innerHTML = CODAINI_SVG;

    const wrap = document.createElement("div");
    wrap.className = "msg-bubble-wrap";

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = text;
    wrap.appendChild(bubble);

    if (!isError) {
        const actions = document.createElement("div");
        actions.className = "msg-actions";

        const copyBtn = document.createElement("button");
        copyBtn.type = "button";
        copyBtn.className = "btn-copy";
        copyBtn.textContent = "Copiar";
        copyBtn.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(text);
                copyBtn.textContent = "Copiado ✓";
                setTimeout(() => {
                    copyBtn.textContent = "Copiar";
                }, 1500);
            } catch {
                copyBtn.textContent = "No copiado";
            }
        });
        actions.appendChild(copyBtn);

        if (latencia) {
            const lat = document.createElement("span");
            lat.className = "latency-pill";
            lat.textContent = `Latencia: ${latencia}`;
            actions.appendChild(lat);
        }

        wrap.appendChild(actions);
    }

    row.appendChild(avatar);
    row.appendChild(wrap);
    return row;
}

function createUserRow(text) {
    const row = document.createElement("div");
    row.className = "msg-row user";

    const wrap = document.createElement("div");
    wrap.className = "msg-bubble-wrap";

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = text;
    wrap.appendChild(bubble);

    row.appendChild(wrap);
    return row;
}

function renderChatMessages() {
    const list = agentMessages[activeAgent] || [];
    chatMessages.replaceChildren();

    if (list.length === 0) {
        chatMessages.appendChild(welcomeHero);
        welcomeHero.style.display = "block";
    } else {
        list.forEach((item) => {
            if (item.role === "user") {
                chatMessages.appendChild(createUserRow(item.content));
            } else {
                chatMessages.appendChild(
                    createAssistantRow(item.content, item.latencia, item.isError)
                );
            }
        });
    }

    updateHeaderInfo();
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function fetchJsonSafe(url, options = {}) {
    const response = await fetch(url, options);
    const raw = await response.text();
    let data;
    try {
        data = JSON.parse(raw);
    } catch {
        throw new Error("El servidor devolvió una respuesta no válida.");
    }
    if (!response.ok) {
        throw new Error(data.error || "Error en la solicitud.");
    }
    return data;
}

async function loadConversations() {
    try {
        const data = await fetchJsonSafe("/api/conversaciones");
        const items = data.conversaciones || [];
        const activeConvId = agentConversations[activeAgent];

        conversationsList.replaceChildren();

        if (items.length === 0) {
            const empty = document.createElement("p");
            empty.className = "history-empty";
            empty.textContent = "Aún no hay conversaciones guardadas.";
            conversationsList.appendChild(empty);
            return;
        }

        items.forEach((conv) => {
            const row = document.createElement("div");
            row.className = "history-item";
            if (conv.conversation_id === activeConvId) {
                row.classList.add("active");
            }

            const main = document.createElement("div");
            main.className = "history-item-main";

            const title = document.createElement("span");
            title.className = "history-item-title";
            title.textContent = conv.titulo || "Conversación sin título";

            const meta = document.createElement("span");
            meta.className = "history-item-meta";
            const agentTag = conv.agent_key === "agente2" ? "Soporte TI" : "Portafolio & BD";
            meta.textContent = `${agentTag} • ${conv.actualizado_en || ""}`;

            main.appendChild(title);
            main.appendChild(meta);

            main.addEventListener("click", () => {
                restoreConversation(conv.conversation_id);
            });

            const delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "btn-delete-conv";
            delBtn.title = "Eliminar conversación";
            delBtn.textContent = "🗑";
            delBtn.addEventListener("click", async (e) => {
                e.stopPropagation();
                await deleteConversation(conv.conversation_id);
            });

            row.appendChild(main);
            row.appendChild(delBtn);
            conversationsList.appendChild(row);
        });
    } catch (error) {
        conversationsList.replaceChildren();
        const err = document.createElement("p");
        err.className = "history-empty";
        err.textContent = error.message;
        conversationsList.appendChild(err);
    }
}

async function restoreConversation(conversationId) {
    try {
        const data = await fetchJsonSafe(`/api/conversaciones/${encodeURIComponent(conversationId)}`);
        const conv = data.conversacion;
        const mensajes = data.mensajes || [];

        const targetAgent = AGENT_LABELS[conv.agent_key] ? conv.agent_key : "agente1";
        setActiveAgent(targetAgent);
        agentConversations[targetAgent] = conv.conversation_id;
        agentMessages[targetAgent] = mensajes.map((m) => ({
            role: m.rol === "user" ? "user" : "assistant",
            content: m.contenido,
            latencia: m.latencia || "",
            isError: false,
        }));

        renderChatMessages();
        await loadConversations();
    } catch (error) {
        alert(error.message);
    }
}

async function deleteConversation(conversationId) {
    try {
        await fetchJsonSafe(`/api/conversaciones/${encodeURIComponent(conversationId)}`, {
            method: "DELETE",
        });

        Object.keys(agentConversations).forEach((key) => {
            if (agentConversations[key] === conversationId) {
                agentConversations[key] = null;
                agentMessages[key] = [];
            }
        });

        renderChatMessages();
        await loadConversations();
    } catch (error) {
        alert(error.message);
    }
}

async function sendMessage(text) {
    const cleanText = text.trim();
    if (!cleanText) return;

    agentMessages[activeAgent].push({
        role: "user",
        content: cleanText,
        latencia: "",
        isError: false,
    });
    renderChatMessages();

    const loadingRow = createAssistantRow("Procesando respuesta en Microsoft Foundry...", "", false);
    chatMessages.appendChild(loadingRow);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    chatInput.value = "";
    chatSendBtn.disabled = true;

    try {
        const data = await fetchJsonSafe("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                agent: activeAgent,
                message: cleanText,
                conversation_id: agentConversations[activeAgent],
            }),
        });

        agentConversations[activeAgent] = data.conversation_id;
        agentMessages[activeAgent].push({
            role: "assistant",
            content: data.reply,
            latencia: data.latencia || "",
            isError: false,
        });

        renderChatMessages();
        await loadConversations();
    } catch (error) {
        agentMessages[activeAgent].push({
            role: "assistant",
            content: error.message,
            latencia: "",
            isError: true,
        });
        renderChatMessages();
    } finally {
        chatSendBtn.disabled = false;
        chatInput.focus();
    }
}

toggleSidebarBtn.addEventListener("click", () => {
    sidebar.classList.toggle("collapsed");
});

newConversationBtn.addEventListener("click", () => {
    agentConversations[activeAgent] = null;
    agentMessages[activeAgent] = [];
    renderChatMessages();
    loadConversations();
    chatInput.focus();
});

agentCards.forEach((card) => {
    card.addEventListener("click", () => {
        const nextAgent = card.dataset.agent;
        if (!nextAgent || nextAgent === activeAgent) return;
        setActiveAgent(nextAgent);
        renderChatMessages();
        loadConversations();
        chatInput.focus();
    });
});

refreshHistoryBtn.addEventListener("click", () => {
    loadConversations();
});

fullChatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    await sendMessage(chatInput.value);
});

suggestionChips.forEach((chip) => {
    chip.addEventListener("click", async () => {
        const targetAgent = chip.dataset.agent;
        const prompt = chip.dataset.prompt || "";
        if (targetAgent && AGENT_LABELS[targetAgent] && activeAgent !== targetAgent) {
            setActiveAgent(targetAgent);
            renderChatMessages();
            await loadConversations();
        }
        await sendMessage(prompt);
    });
});

downloadTxtBtn.addEventListener("click", () => {
    const list = agentMessages[activeAgent] || [];
    if (list.length === 0) {
        alert("No hay mensajes en la conversación actual para descargar.");
        return;
    }

    const convId = agentConversations[activeAgent] || "sin-id";
    const header = [
        "RESUMEN DE CONVERSACIÓN - CODAINI",
        `Agente: ${AGENT_LABELS[activeAgent]}`,
        `Conversation ID: ${convId}`,
        `Fecha de exportación: ${new Date().toLocaleString()}`,
        "=".repeat(60),
        "",
    ];

    const body = list.map((msg) => {
        const speaker = msg.role === "user" ? "USUARIO" : "CODAINI IA";
        const meta = msg.latencia ? ` (Latencia: ${msg.latencia})` : "";
        return `[${speaker}${meta}]\n${msg.content}\n`;
    });

    const blob = new Blob([header.concat(body).join("\n")], {
        type: "text/plain;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `codaini-resumen-${activeAgent}-${Date.now()}.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
});

renderChatMessages();
loadConversations();
