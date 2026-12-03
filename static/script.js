const widget = document.getElementById("chatWidget");
const toggleBtn = document.getElementById("toggleChatBtn");
const openWidgetBtn = document.getElementById("openWidgetBtn");
const resizeHandle = document.getElementById("resizeHandle");

const widgetForm = document.getElementById("widgetChatForm");
const widgetAgentSelect = document.getElementById("widgetAgentSelect");
const widgetMessageInput = document.getElementById("widgetMessageInput");
const widgetMessages = document.getElementById("widgetMessages");
const widgetNewChatBtn = document.getElementById("widgetNewChatBtn");
const widgetSendBtn = document.getElementById("widgetSendBtn");

// Memoria independiente de conversation_id por agente en el widget flotante (Reto 01)
const widgetConversations = {
    agente1: null,
    agente2: null,
};

const widgetHistories = {
    agente1: [
        {
            text: "Hola, soy el Agente 1 (Portafolio & BD). Puedes consultarme sobre casos del portafolio o proyectos activos en vivo como PRJ-205.",
            type: "bot",
            meta: "",
        },
    ],
    agente2: [
        {
            text: "Hola, soy el Agente 2 (Soporte TI). Puedo ayudarte con diagnósticos de SQL Server, MySQL, APIs REST, CORS o compilación.",
            type: "bot",
            meta: "",
        },
    ],
};

function renderWidgetMessages() {
    widgetMessages.replaceChildren();
    const activeAgent = widgetAgentSelect.value;
    const history = widgetHistories[activeAgent] || [];

    history.forEach((msg) => {
        const item = document.createElement("div");
        item.className = `message ${msg.type}`;
        item.textContent = msg.text;

        if (msg.meta) {
            const meta = document.createElement("span");
            meta.className = "message-meta";
            meta.textContent = msg.meta;
            item.appendChild(meta);
        }

        widgetMessages.appendChild(item);
    });

    widgetMessages.scrollTop = widgetMessages.scrollHeight;
}

function addWidgetMessage(agentKey, text, type, meta = "") {
    widgetHistories[agentKey].push({ text, type, meta });
    if (widgetAgentSelect.value === agentKey) {
        renderWidgetMessages();
    }
}

function abrirWidgetAgente(agentKey) {
    widget.classList.remove("minimized");
    toggleBtn.textContent = "—";
    if (widgetAgentSelect.value !== agentKey) {
        widgetAgentSelect.value = agentKey;
        renderWidgetMessages();
    }
    widgetMessageInput.focus();
}

window.abrirWidgetAgente = abrirWidgetAgente;

toggleBtn.addEventListener("click", () => {
    widget.classList.toggle("minimized");
    toggleBtn.textContent = widget.classList.contains("minimized") ? "+" : "—";
});

openWidgetBtn.addEventListener("click", () => {
    widget.classList.remove("minimized");
    toggleBtn.textContent = "—";
    widgetMessageInput.focus();
});

widgetAgentSelect.addEventListener("change", () => {
    renderWidgetMessages();
});

widgetNewChatBtn.addEventListener("click", () => {
    const activeAgent = widgetAgentSelect.value;
    widgetConversations[activeAgent] = null;
    widgetHistories[activeAgent] = [
        {
            text: "Nueva consulta iniciada. El contexto anterior de este agente fue reiniciado.",
            type: "system-note",
            meta: "",
        },
    ];
    renderWidgetMessages();
    widgetMessageInput.focus();
});

widgetForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = widgetMessageInput.value.trim();
    if (!message) return;

    const activeAgent = widgetAgentSelect.value;
    addWidgetMessage(activeAgent, message, "user");
    widgetMessageInput.value = "";
    widgetSendBtn.disabled = true;

    const typingNode = document.createElement("div");
    typingNode.className = "message bot";
    typingNode.textContent = "Consultando asistente...";
    widgetMessages.appendChild(typingNode);
    widgetMessages.scrollTop = widgetMessages.scrollHeight;

    try {
        const response = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                agent: activeAgent,
                message: message,
                conversation_id: widgetConversations[activeAgent],
            }),
        });

        const rawText = await response.text();
        let data;
        try {
            data = JSON.parse(rawText);
        } catch {
            throw new Error("Respuesta inesperada del servidor.");
        }

        if (!response.ok) {
            throw new Error(data.error || "No se pudo obtener respuesta del servidor.");
        }

        widgetConversations[activeAgent] = data.conversation_id;
        const metaText = data.latencia ? `Tiempo de respuesta: ${data.latencia}` : "";
        addWidgetMessage(activeAgent, data.reply, "bot", metaText);
    } catch (error) {
        addWidgetMessage(activeAgent, error.message, "error");
    } finally {
        widgetSendBtn.disabled = false;
        widgetMessageInput.focus();
    }
});

// Redimensionar arrastrando la esquina superior izquierda
let isResizing = false;
let startX = 0;
let startY = 0;
let startWidth = 0;
let startHeight = 0;

resizeHandle.addEventListener("mousedown", (e) => {
    e.preventDefault();
    isResizing = true;
    startX = e.clientX;
    startY = e.clientY;
    startWidth = widget.offsetWidth;
    startHeight = widget.offsetHeight;
    document.body.style.userSelect = "none";
});

document.addEventListener("mousemove", (e) => {
    if (!isResizing) return;
    const newWidth = startWidth + (startX - e.clientX);
    const newHeight = startHeight + (startY - e.clientY);

    if (newWidth >= 340 && newWidth <= window.innerWidth - 32) {
        widget.style.width = `${newWidth}px`;
    }
    if (newHeight >= 390 && newHeight <= window.innerHeight - 32) {
        widget.style.height = `${newHeight}px`;
    }
});

document.addEventListener("mouseup", () => {
    if (isResizing) {
        isResizing = false;
        document.body.style.userSelect = "";
    }
});

renderWidgetMessages();
