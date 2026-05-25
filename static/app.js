let history = [];
let modifyMode = false;                 // true: 生成修改建议；false: 不用修改建议

let isSending = false;

let currentConversationId = null;
let conversations = [];
let pendingRenameConversationId = null;
let selectedFileSet = new Set();

let currentModel = "";
let currentModelName = "";
let modelOptions = [];
// ============================================================
// 基础读取函数
// ============================================================

function getProjectPaths() {
    const inputs = document.querySelectorAll(".project-path-input");

    return Array.from(inputs)
        .map(input => input.value.trim())
        .filter(value => value.length > 0);
}

function populateProjectPathInputs(paths) {
    const container = document.getElementById("projectPathsContainer");
    if (!container) return;
    container.innerHTML = "";
    if (!paths || paths.length === 0) {
        paths = [""];
    }
    paths.forEach(path => {
        const row = document.createElement("div");
        row.className = "project-path-row";
        const input = document.createElement("input");
        input.type = "text";
        input.className = "project-path-input";
        input.value = path;
        const btn = document.createElement("button");
        btn.className = "remove-path-btn";
        btn.textContent = "−";
        btn.addEventListener("click", () => row.remove());
        row.appendChild(input);
        row.appendChild(btn);
        container.appendChild(row);
    });
}

function getModelDisplayName(modelId) {
    if (!modelId) {
        return currentModelName || currentModel || "AI";
    }

    for (const group of modelOptions) {
        for (const model of group.models || []) {
            if (model.id === modelId) {
                return model.name || model.id;
            }
        }
    }

    return modelId;
}


function updateModelButton() {
    const btn = document.getElementById("modelSettingsBtn");

    if (!btn) {
        return;
    }

    btn.textContent = `🤖 模型：${currentModelName || getModelDisplayName(currentModel)}`;
}


function getAssistantName(meta = {}) {
    return meta.model_name || getModelDisplayName(meta.model || currentModel) || "AI";
}

// 绑定添加路径按钮
document.addEventListener("DOMContentLoaded", () => {
    const addBtn = document.getElementById("addProjectPathBtn");
    if (addBtn) {
        addBtn.addEventListener("click", () => {
            const container = document.getElementById("projectPathsContainer");
            if (!container) return;
            const row = document.createElement("div");
            row.className = "project-path-row";
            const input = document.createElement("input");
            input.type = "text";
            input.className = "project-path-input";
            const btn = document.createElement("button");
            btn.className = "remove-path-btn";
            btn.textContent = "−";
            btn.addEventListener("click", () => row.remove());
            row.appendChild(input);
            row.appendChild(btn);
            container.appendChild(row);
        });
    }
    // 初始化时如果没用路径就置空
    if (document.getElementById("projectPathsContainer")) {
        populateProjectPathInputs([]);
    }
});

function getFiles() {
    const raw = document.getElementById("fileList").value.trim();

    if (!raw) {
        return [];
    }

    return raw
        .split(/[,，\n;；]+/)
        .map(item => item.trim())
        .filter(Boolean);
}

function setFilesFromSelectedSet() {
    const files = Array.from(selectedFileSet).sort();
    const fileList = document.getElementById("fileList");

    if (fileList) {
        fileList.value = files.join(", ");
    }

    updateSelectedFilesSummary();
}


function updateSelectedFilesSummary() {
    const summary = document.getElementById("selectedFilesSummary");

    if (!summary) {
        return;
    }

    const files = Array.from(selectedFileSet).sort();

    if (files.length === 0) {
        summary.textContent = "当前未勾选重点阅读文件。普通聊天只提供项目结构；生成修改建议时会按当前策略读取项目文件。";
        return;
    }

    summary.textContent = `已勾选 ${files.length} 个重点阅读文件：${files.join(", ")}`;
}

function loadSelectedSetFromFileList() {
    selectedFileSet = new Set(getFiles());
    updateSelectedFilesSummary();
}

function getMessage() {
    return document.getElementById("messageInput").value.trim();
}

async function loadModelOptions() {
    if (modelOptions.length > 0) {
        return;
    }

    try {
        const response = await fetch("/api/models", {
            method: "GET",
            cache: "no-store",
            credentials: "same-origin",
            headers: {
                "Accept": "application/json",
            },
        });

        const text = await response.text();
        let result = null;

        try {
            result = text ? JSON.parse(text) : {};
        } catch (error) {
            showGlobalError(
                "加载模型列表失败：服务器返回的不是 JSON。\n" +
                `HTTP 状态：${response.status}\n` +
                `返回内容：${text.slice(0, 500)}`
            );
            return;
        }

        if (!response.ok || !result.ok) {
            showGlobalError(
                "加载模型列表失败：\n" +
                (result.error || result.detail || `HTTP ${response.status}`)
            );
            return;
        }

        modelOptions = Array.isArray(result.model_options)
            ? result.model_options
            : [];

        if (!currentModel) {
            currentModel = result.default_model || "";
        }

        if (!currentModelName) {
            currentModelName = result.default_model_name || getModelDisplayName(currentModel);
        }

        updateModelButton();
    } catch (error) {
        showGlobalError(
            "加载模型列表网络错误：\n" +
            `${error.message}\n` +
            `当前页面：${window.location.href}`
        );
    }
}

async function postJson(url, data) {
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 60000);
        const response = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            cache: "no-store",
            credentials: "same-origin",
            body: JSON.stringify(data),
            signal: controller.signal,
        });
        clearTimeout(timeoutId);

        const text = await response.text();

        let result = null;

        try {
            result = text ? JSON.parse(text) : {};
        } catch (error) {
            return {
                ok: false,
                error:
                    `服务器返回的不是 JSON。\n` +
                    `请求地址：${url}\n` +
                    `HTTP 状态：${response.status}\n` +
                    `返回内容：${text.slice(0, 500)}`,
            };
        }

        if (!response.ok) {
            return {
                ok: false,
                error: result.detail
                    ? JSON.stringify(result.detail, null, 2)
                    : result.error || `请求失败：HTTP ${response.status}`,
            };
        }

        return result;
    } catch (error) {
        return {
            ok: false,
            error:
                `网络错误：${error.message}\n` +
                `请求地址：${url}\n` +
                `当前页面：${window.location.href}`,
        };
    }
}

function showGlobalError(message) {
    console.error(message);

    let box = document.getElementById("globalErrorBox");

    if (!box) {
        alert(message);
        return;
    }

    box.textContent = message;
    box.style.display = "block";
}


function clearGlobalError() {
    const box = document.getElementById("globalErrorBox");

    if (!box) {
        return;
    }

    box.textContent = "";
    box.style.display = "none";
}

// ============================================================
// 消息渲染
// ============================================================

function addMessage(role, content, meta = {}) {
    const container = document.getElementById("chatMessages");

    const wrapper = document.createElement("div");
    wrapper.className = "message-wrapper";

    const header = document.createElement("div");
    header.className = "message-header";

    const name = document.createElement("span");
    name.className = "message-name";
    name.textContent = role === "user" ? "zhnzh" : getAssistantName(meta);
    header.appendChild(name);

    if (role === "assistant" && meta.has_suggestions) {
        const btn = document.createElement("button");
        btn.className = "view-suggestion-btn";
        btn.textContent = "查看建议";

        btn.addEventListener("click", (event) => {
            event.stopPropagation();

            const suggestions =
                meta.metadata && Array.isArray(meta.metadata.suggestions)
                    ? meta.metadata.suggestions
                    : [];

            const checks =
                meta.metadata && Array.isArray(meta.metadata.suggestion_checks)
                    ? meta.metadata.suggestion_checks
                    : Array.isArray(meta.suggestion_checks)
                        ? meta.suggestion_checks
                        : [];

            const rawAnswer =
                meta.metadata?.raw_answer ||
                meta.suggestion_raw ||
                "";

            renderSuggestions(suggestions, checks, rawAnswer);
            openSuggestionPanel();

            if (suggestions.length > 0) {
                document.getElementById("suggestionStatus").textContent =
                    `已加载该条对话对应的 ${suggestions.length} 条修改建议。`;
            } else {
                document.getElementById("suggestionStatus").textContent =
                    "该条对话没有解析出有效 JSON 修改建议，原始回复如下。";
            }
        });

        header.appendChild(btn);
    }

    const body = document.createElement("div");
    body.className = "message " + role + " message-body";
    body.innerHTML = renderMarkdownText(content);

    wrapper.appendChild(header);
    wrapper.appendChild(body);

    container.appendChild(wrapper);
    container.scrollTop = container.scrollHeight;

    return wrapper;
}

function escapeHtml(text) {
    return String(text ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}


function renderInlineMarkdown(text) {
    let html = escapeHtml(text);

    html = html.replace(
        /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
        '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );

    html = html.replace(/`([^`]+)`/g, "<code>$1</code>");
    html = html.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    html = html.replace(/\*([^*]+)\*/g, "<em>$1</em>");

    return html;
}


function renderMarkdownParagraphBlock(block) {
    const lines = block.split("\n");

    if (lines.every(line => /^-\s+/.test(line.trim()))) {
        const items = lines
            .map(line => line.trim().replace(/^-\s+/, ""))
            .map(item => `<li>${renderInlineMarkdown(item)}</li>`)
            .join("");

        return `<ul>${items}</ul>`;
    }

    if (lines.every(line => /^\d+\.\s+/.test(line.trim()))) {
        const items = lines
            .map(line => line.trim().replace(/^\d+\.\s+/, ""))
            .map(item => `<li>${renderInlineMarkdown(item)}</li>`)
            .join("");

        return `<ol>${items}</ol>`;
    }

    const headingMatch = block.match(/^(#{1,6})\s+(.+)$/);

    if (headingMatch) {
        const level = headingMatch[1].length;
        return `<h${level}>${renderInlineMarkdown(headingMatch[2])}</h${level}>`;
    }

    return `<p>${lines.map(renderInlineMarkdown).join("<br>")}</p>`;
}


function renderMarkdownText(text) {
    const raw = String(text ?? "").replace(/\r\n/g, "\n").replace(/\r/g, "\n");
    const parts = raw.split(/```/);
    const htmlParts = [];

    for (let index = 0; index < parts.length; index += 1) {
        const part = parts[index];

        if (index % 2 === 1) {
            const lines = part.replace(/^\n/, "").split("\n");

            let language = "";

            if (lines.length > 0 && /^[A-Za-z0-9_+#.-]+$/.test(lines[0].trim())) {
                language = lines.shift().trim();
            }

            const code = lines.join("\n").replace(/\n$/, "");

            htmlParts.push(
                `<pre><code data-language="${escapeHtml(language)}">${escapeHtml(code)}</code></pre>`
            );

            continue;
        }

        const blocks = part
            .split(/\n{2,}/)
            .map(block => block.trim())
            .filter(Boolean);

        htmlParts.push(
            blocks.map(renderMarkdownParagraphBlock).join("")
        );
    }

    return htmlParts.join("");
}

function renderHistory() {
    const container = document.getElementById("chatMessages");
    container.innerHTML = "";

    history.forEach((item) => {
        const hasSuggestions =
            item.has_suggestions ||
            (
                item.metadata &&
                Array.isArray(item.metadata.suggestions)
            );

        let displayContent = item.content || "";

        if (item.role === "assistant" && hasSuggestions) {
            displayContent = displayContent || "已生成修改建议，请在右侧面板查看。";
        }

        addMessage(item.role, displayContent, item);
    });
}


// ============================================================
// 对话列表
// ============================================================

async function refreshConversationList() {
    try {
        const response = await fetch("/api/conversations/list", {
            method: "GET",
            cache: "no-store",
            credentials: "same-origin",
            headers: {
                "Accept": "application/json",
            },
        });

        const text = await response.text();

        let result = null;

        try {
            result = text ? JSON.parse(text) : {};
        } catch (error) {
            showGlobalError(
                "加载对话列表失败：服务器返回的不是 JSON。\n" +
                `HTTP 状态：${response.status}\n` +
                `返回内容：${text.slice(0, 500)}`
            );
            return;
        }

        if (!response.ok || !result.ok) {
            showGlobalError(
                "加载对话列表失败：\n" +
                (result.error || result.detail || `HTTP ${response.status}`)
            );
            return;
        }

        conversations = result.conversations || [];
        renderConversationList();
        clearGlobalError();
    } catch (error) {
        showGlobalError(
            "加载对话列表网络错误：\n" +
            `${error.message}\n` +
            `当前页面：${window.location.href}`
        );
    }
}

function renderConversationList() {
    const container = document.getElementById("conversationList");

    if (!container) {
        return;
    }

    container.innerHTML = "";

    if (conversations.length === 0) {
        const empty = document.createElement("div");
        empty.className = "conv-empty";
        empty.textContent = "暂无对话";
        container.appendChild(empty);
        return;
    }

    for (const conv of conversations) {
        const item = document.createElement("div");
        item.className = "conv-item" + (conv.id === currentConversationId ? " active" : "");
        item.dataset.conversationId = conv.id;

        const title = document.createElement("div");
        title.className = "conv-title";
        title.dataset.conversationId = conv.id;

        const displayTitle =
            conv.title ||
            getProjectNameFromPath(conv.project_path) ||
            conv.id;

        title.textContent = displayTitle;

        title.title = [
            `名称: ${conv.title || ""}`,
            `ID: ${conv.id}`,
            `项目: ${conv.project_path || ""}`,
            `消息数: ${conv.history_length || 0}`,
            `标题类型: ${conv.manual_title ? "手动标题" : "自动标题"}`,
            `更新时间: ${conv.updated_at || ""}`,
            "双击标题可重命名",
        ].join("\n");

        item.appendChild(title);

        const buttonGroup = document.createElement("div");
        buttonGroup.className = "conv-button-group";

        const deleteBtn = document.createElement("button");
        deleteBtn.type = "button";
        deleteBtn.className = "conv-delete-btn";
        deleteBtn.dataset.action = "delete";
        deleteBtn.dataset.conversationId = conv.id;
        deleteBtn.textContent = "删除";
        deleteBtn.title = "删除对话";

        buttonGroup.appendChild(deleteBtn);
        item.appendChild(buttonGroup);

        container.appendChild(item);
    }
}

async function handleConversationListClick(event) {
    const actionElement = event.target.closest("[data-action]");
    const itemElement = event.target.closest(".conv-item");

    if (!itemElement) {
        return;
    }

    const conversationId =
        actionElement?.dataset.conversationId ||
        itemElement.dataset.conversationId;

    if (!conversationId) {
        return;
    }

    if (actionElement) {
        event.preventDefault();
        event.stopPropagation();

        const action = actionElement.dataset.action;



        if (action === "delete") {
            await deleteConversation(conversationId);
            return;
        }
    }

    await switchConversation(conversationId);
}

async function handleConversationListDoubleClick(event) {
    const titleElement = event.target.closest(".conv-title");

    if (!titleElement) {
        return;
    }

    event.preventDefault();
    event.stopPropagation();

    const conversationId = titleElement.dataset.conversationId;

    if (!conversationId) {
        return;
    }

    const conv = conversations.find(item => item.id === conversationId);
    const oldTitle =
        conv?.title ||
        getProjectNameFromPath(conv?.project_path || "") ||
        conversationId;

    renameConversation(conversationId, oldTitle);
}

async function deleteConversation(conversationId) {
    if (!conversationId) {
        return;
    }

    const ok = confirm("确认删除这个对话吗？");

    if (!ok) {
        return;
    }

    const result = await postJson("/api/conversations/delete", {
        conversation_id: conversationId,
    });

    if (!result.ok) {
        alert(result.error);
        return;
    }

    if (currentConversationId === conversationId) {
        currentConversationId = null;
        history = [];

        document.getElementById("chatMessages").innerHTML = "";
        document.getElementById("projectTreeContainer").textContent = "尚未加载项目";
        document.getElementById("suggestionContent").innerHTML = "";
        document.getElementById("suggestionStatus").textContent = "暂无修改建议。";
    }

    await refreshConversationList();

    if (!currentConversationId && conversations.length > 0) {
        await switchConversation(conversations[0].id);
    }
}

function getProjectNameFromPath(path) {
    if (!path) {
        return "";
    }

    const normalized = path.replace(/\\/g, "/");
    const parts = normalized.split("/").filter(Boolean);

    return parts.length > 0 ? parts[parts.length - 1] : path;
}

async function switchConversation(conversationId) {
    const result = await postJson("/api/conversations/load", {
        conversation_id: conversationId,
    });

    if (!result.ok) {
        showGlobalError("打开对话失败：\n" + result.error);
        return;
    }

    clearGlobalError();

    const conversation = result.conversation;
    currentConversationId = conversation.id;
    history = conversation.history || [];

    currentModel = conversation.model || currentModel;
    currentModelName = conversation.model_name || getModelDisplayName(currentModel);
    updateModelButton();

    const projectPaths =
        Array.isArray(conversation.project_paths) && conversation.project_paths.length > 0
            ? conversation.project_paths
            : conversation.project_path
                ? [conversation.project_path]
                : [];

    populateProjectPathInputs(projectPaths);

    document.getElementById("fileList").value = (conversation.files || []).join(", ");
    loadSelectedSetFromFileList();

    renderHistory();

    document.getElementById("projectTreeContainer").textContent =
        projectPaths.length > 0
            ? "项目路径已加载，点击“重新加载项目”可刷新项目结构。"
            : "当前对话未关联项目路径，可作为普通 AI 对话使用。";

    await refreshConversationList();
}

async function createNewConversation() {
    const projectPaths = getProjectPaths();

    const result = await postJson("/api/conversations/create", {
        project_paths: projectPaths,
        project_path: projectPaths.length > 0 ? projectPaths[0] : "",
        files: getFiles(),
        title: null,
        model: currentModel,
    });

    if (!result.ok) {
        alert(result.error);
        return;
    }

    await refreshConversationList();
    await switchConversation(result.conversation.id);
}

async function createNewConversationSilently() {
    const result = await postJson("/api/conversations/create", {
        project_paths: [],
        project_path: "",
        files: [],
        title: null,
        model: currentModel,
    });

    if (!result.ok) {
        console.error("自动创建默认对话失败：", result.error);
        return;
    }

    await refreshConversationList();
    await switchConversation(result.conversation.id);
}

function renameConversation(conversationId, oldTitle) {
    if (!conversationId) {
        showRenameStatus("重命名失败：缺少 conversationId", true);
        return;
    }

    pendingRenameConversationId = conversationId;

    const input = document.getElementById("renameInput");
    const status = document.getElementById("renameStatus");

    input.value = oldTitle || "";
    status.textContent = "";

    openRenameModal();

    setTimeout(() => {
        input.focus();
        input.select();
    }, 50);
}

async function submitRenameConversation() {
    if (!pendingRenameConversationId) {
        showRenameStatus("没有选中的对话。", true);
        return;
    }

    const input = document.getElementById("renameInput");
    const title = input.value.trim();

    if (!title) {
        showRenameStatus("对话名称不能为空。", true);
        return;
    }

    const result = await postJson("/api/conversations/update", {
        conversation_id: pendingRenameConversationId,
        title: title,
    });

    if (!result.ok) {
        showRenameStatus("重命名失败：" + result.error, true);
        return;
    }

    showRenameStatus("重命名成功。", false);

    await refreshConversationList();

    if (pendingRenameConversationId === currentConversationId) {
        await switchConversation(pendingRenameConversationId);
    }

    setTimeout(() => {
        closeRenameModal();
    }, 250);
}

function showRenameStatus(message, isError = false) {
    const status = document.getElementById("renameStatus");

    status.textContent = message;
    status.classList.toggle("error", isError);
}



// ============================================================
// 项目设置
// ============================================================

function renderFileTreeNodes(nodes, projectPath) {
    const wrapper = document.createElement("div");
    wrapper.className = "file-tree-list";

    for (const node of nodes || []) {
        const row = document.createElement("div");
        row.className = "file-tree-row " + node.type;

        if (node.type === "dir") {
            const toggle = document.createElement("button");
            toggle.type = "button";
            toggle.className = "file-tree-toggle";
            toggle.textContent = "−";

            const icon = document.createElement("span");
            icon.textContent = "📁";

            const name = document.createElement("span");
            name.textContent = node.name;

            row.appendChild(toggle);
            row.appendChild(icon);
            row.appendChild(name);

            const childrenBox = document.createElement("div");
            childrenBox.className = "file-tree-children";
            childrenBox.appendChild(renderFileTreeNodes(node.children || [], projectPath));

            toggle.addEventListener("click", () => {
                const collapsed = childrenBox.style.display === "none";
                childrenBox.style.display = collapsed ? "block" : "none";
                toggle.textContent = collapsed ? "−" : "+";
            });

            wrapper.appendChild(row);
            wrapper.appendChild(childrenBox);
            continue;
        }

        if (node.type === "file") {
            const spacer = document.createElement("span");
            spacer.style.width = "22px";
            spacer.style.display = "inline-block";

            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.className = "file-tree-checkbox";
            checkbox.checked = selectedFileSet.has(node.path);

            const icon = document.createElement("span");
            icon.textContent = "📄";

            const name = document.createElement("span");
            name.textContent = node.name;
            name.title = node.path;

            checkbox.addEventListener("change", () => {
                if (checkbox.checked) {
                    selectedFileSet.add(node.path);
                } else {
                    selectedFileSet.delete(node.path);
                }

                setFilesFromSelectedSet();
            });

            row.appendChild(spacer);
            row.appendChild(checkbox);
            row.appendChild(icon);
            row.appendChild(name);

            wrapper.appendChild(row);
        }
    }

    return wrapper;
}

async function loadProjectTreesOnly(projectPaths) {
    const container = document.getElementById("projectTreeContainer");

    if (!container) {
        return;
    }

    loadSelectedSetFromFileList();

    if (!projectPaths || projectPaths.length === 0) {
        container.innerHTML = "";

        const empty = document.createElement("div");
        empty.className = "project-tree-empty";
        empty.textContent = "未关联任何项目，可作为普通 AI 对话使用。";

        container.appendChild(empty);
        return;
    }

    container.innerHTML = "";

    for (const path of projectPaths) {
        const itemDiv = document.createElement("div");
        itemDiv.className = "file-tree-project";

        const title = document.createElement("div");
        title.className = "file-tree-project-title";
        title.textContent = path;

        const treeBox = document.createElement("div");
        treeBox.className = "file-tree-box";
        treeBox.textContent = "正在加载...";

        itemDiv.appendChild(title);
        itemDiv.appendChild(treeBox);
        container.appendChild(itemDiv);

        try {
            const response = await fetch(
                `/api/project-file-tree?project_path=${encodeURIComponent(path)}`,
                {
                    method: "GET",
                    cache: "no-store",
                    credentials: "same-origin",
                    headers: {
                        "Accept": "application/json",
                    },
                }
            );

            const text = await response.text();
            let result = null;

            try {
                result = text ? JSON.parse(text) : {};
            } catch (error) {
                treeBox.textContent =
                    `⚠ 加载失败：服务器返回的不是 JSON。\n` +
                    `HTTP 状态：${response.status}\n` +
                    text.slice(0, 500);
                continue;
            }

            if (!response.ok || !result.ok) {
                treeBox.textContent = `⚠ 加载失败：${result.error || result.detail || response.status}`;
                continue;
            }

            treeBox.innerHTML = "";

            if (!Array.isArray(result.tree) || result.tree.length === 0) {
                const empty = document.createElement("div");
                empty.className = "file-tree-empty";
                empty.textContent = "没有可勾选的文本代码文件。";
                treeBox.appendChild(empty);
                continue;
            }

            treeBox.appendChild(renderFileTreeNodes(result.tree, path));
        } catch (error) {
            treeBox.textContent = `⚠ 加载失败：${error.message}`;
        }
    }

    updateSelectedFilesSummary();
}

async function loadProject() {
    const projectPaths = getProjectPaths();
    const files = getFiles();

    if (currentConversationId) {
        const updateResult = await postJson("/api/conversations/update", {
            conversation_id: currentConversationId,
            project_paths: projectPaths,
            project_path: projectPaths.length > 0 ? projectPaths[0] : "",
            files: files,
        });

        if (!updateResult.ok) {
            alert("更新当前对话设置失败：" + updateResult.error);
            return;
        }
    } else {
        const createResult = await postJson("/api/conversations/create", {
            project_paths: projectPaths,
            project_path: projectPaths.length > 0 ? projectPaths[0] : "",
            files: files,
            title: null,
            model: currentModel,
        });

        if (!createResult.ok) {
            alert(createResult.error);
            return;
        }

        currentConversationId = createResult.conversation.id;
    }

    await refreshConversationList();

    if (currentConversationId) {
        const current = conversations.find(item => item.id === currentConversationId);

        if (current) {
            current.project_paths = projectPaths;
            current.project_path = projectPaths.length > 0 ? projectPaths[0] : "";
            current.files = files;
        }
    }

    await loadProjectTreesOnly(projectPaths);
}


// ============================================================
// 发送逻辑
// ============================================================

async function handleSend() {
    if (isSending) {
        return;
    }

    if (modifyMode) {
        await sendModifyRequest();
    } else {
        await sendMessage();
    }
}

async function ensureConversationBeforeSend() {
    if (currentConversationId) {
        return true;
    }

    await createNewConversation();

    return !!currentConversationId;
}

async function sendMessage() {
    const ok = await ensureConversationBeforeSend();

    if (!ok) {
        return;
    }

    const message = getMessage();

    if (!message) {
        alert("请输入需求");
        return;
    }

    isSending = true;
    updateSendButton();

    addMessage("user", message);
    document.getElementById("messageInput").value = "";

    try {
        const result = await postJson("/api/chat-by-conversation", {
            conversation_id: currentConversationId,
            message: message,
        });

        if (!result.ok) {
            addMessage("error", result.error);
            return;
        }

        history = result.history || history;
        renderHistory();
        await refreshConversationList();

    } finally {
        isSending = false;
        updateSendButton();
    }
}


async function sendModifyRequest() {
    const ok = await ensureConversationBeforeSend();

    if (!ok) {
        return;
    }

    const message = getMessage();

    if (!message) {
        alert("请输入修改需求");
        return;
    }

    isSending = true;
    updateSendButton();

    openSuggestionPanel();
    document.getElementById("suggestionContent").innerHTML = "";
    document.getElementById("suggestionStatus").textContent =
        "正在读取项目文件并请求模型生成修改建议，项目较大时可能需要较长时间...";

    addMessage("user", message);
    document.getElementById("messageInput").value = "";

    try {
        const result = await postJson("/api/modify-suggestions-by-conversation", {
            conversation_id: currentConversationId,
            message: message,
        });

        if (!result.ok) {
            document.getElementById("suggestionStatus").textContent = result.error;
            addMessage("error", result.error);
            return;
        }

        history = result.history || history;
        renderHistory();
        await refreshConversationList();

        const suggestions = result.suggestions || [];
        const checks = result.suggestion_checks || [];

        renderSuggestions(suggestions, checks, result.raw_answer || result.answer || "");

        if (suggestions.length > 0) {
            document.getElementById("suggestionStatus").textContent =
                `已生成 ${suggestions.length} 条修改建议。`;
        } else {
            document.getElementById("suggestionStatus").textContent =
                "模型返回了内容，但没有解析出有效 JSON 修改建议。原始回复如下。";

            const container = document.getElementById("suggestionContent");
            container.innerHTML = "";

            const rawBox = document.createElement("div");
            rawBox.className = "suggestion-raw";
            rawBox.innerHTML = renderMarkdownText(result.raw_answer || result.answer || "");

            container.appendChild(rawBox);
        }

        await refreshConversationList();

    } finally {
        isSending = false;
        updateSendButton();
    }
}


// ============================================================
// 修改建议渲染与应用
// ============================================================

function renderSuggestions(suggestions, checks = [], rawAnswer = "") {
    const container = document.getElementById("suggestionContent");
    container.innerHTML = "";

    if (!suggestions || suggestions.length === 0) {
        const fallback = document.createElement("div");
        fallback.className = "suggestion-raw";

        if (rawAnswer) {
            fallback.innerHTML = renderMarkdownText(rawAnswer);
        } else {
            fallback.textContent = "没有成功解析出 JSON 修改建议，也没有拿到模型原始回复。";
        }

        container.appendChild(fallback);
        return;
    }

    for (const [index, sug] of suggestions.entries()) {
        const check = sug.check || checks[index] || {};

        const card = document.createElement("div");
        card.className = "suggestion-card";

        const desc = document.createElement("div");
        desc.className = "suggestion-desc";
        desc.textContent = `${index + 1}. ${sug.description || "未命名修改"}`;
        card.appendChild(desc);

        const meta = document.createElement("div");
        meta.className = "suggestion-meta";
        meta.textContent = [
            `操作：${sug.action || "未知"}`,
            sug.file ? `文件：${sug.file}` : "",
            sug.start_line ? `起始行：${sug.start_line}` : "",
            sug.end_line ? `结束行：${sug.end_line}` : "",
            sug.after_line ? `插入到第 ${sug.after_line} 行后` : "",
        ].filter(Boolean).join("；");
        card.appendChild(meta);

        const checkBox = document.createElement("div");
        checkBox.className = check.ok ? "suggestion-check ok" : "suggestion-check bad";
        checkBox.textContent = check.reason
            ? `检查结果：${check.reason}`
            : "检查结果：暂无";
        card.appendChild(checkBox);

        if (sug.original_code !== undefined) {
            const oldTitle = document.createElement("div");
            oldTitle.className = "code-title";
            oldTitle.textContent = "原代码";
            card.appendChild(oldTitle);

            const oldCode = document.createElement("textarea");
            oldCode.className = "suggestion-code old-code";
            oldCode.readOnly = true;
            oldCode.value = sug.original_code || "";
            oldCode.rows = Math.min(
                Math.max((sug.original_code || "").split("\n").length, 4),
                14,
            );
            card.appendChild(oldCode);
        }

        if (sug.new_code !== undefined || sug.code !== undefined) {
            const newTitle = document.createElement("div");
            newTitle.className = "code-title";
            newTitle.textContent = "修改后代码";
            card.appendChild(newTitle);

            const newCode = document.createElement("textarea");
            newCode.className = "suggestion-code new-code";
            newCode.readOnly = true;
            newCode.value = sug.new_code || sug.code || "";
            newCode.rows = Math.min(Math.max((sug.new_code || sug.code || "").split("\n").length, 4), 14);
            card.appendChild(newCode);
        }

        const applyBtn = document.createElement("button");
        applyBtn.className = "apply-btn";
        applyBtn.textContent = check.ok === false ? "检查未通过，不能应用" : "应用此修改";
        applyBtn.disabled = check.ok === false;

        applyBtn.addEventListener("click", async () => {
            const ok = confirm(`确认应用这条修改吗？\n\n${sug.description || ""}`);

            if (!ok) {
                return;
            }

            applyBtn.disabled = true;
            applyBtn.textContent = "正在应用...";

            try {
                const projectPaths = getProjectPaths();

                const result = await postJson("/api/apply-modification", {
                    conversation_id: currentConversationId,
                    project_path: projectPaths.length > 0 ? projectPaths[0] : null,
                    action: sug.action,
                    file: sug.file ?? null,
                    start_line: sug.start_line ?? null,
                    end_line: sug.end_line ?? null,
                    after_line: sug.after_line ?? null,
                    expected_old_code: sug.expected_old_code ?? sug.original_code ?? null,
                    anchor_code: sug.anchor_code ?? sug.original_code ?? null,
                    code: sug.code ?? sug.new_code ?? "",
                });

                if (result.ok) {
                    applyBtn.textContent = "已应用 ✓";
                    applyBtn.style.background = "#16a34a";

                    if (result.message) {
                        document.getElementById("suggestionStatus").textContent = result.message;
                    }

                    await loadProjectTreesOnly(getProjectPaths());
                } else {
                    applyBtn.textContent = "应用失败";
                    applyBtn.style.background = "#dc2626";
                    alert("应用失败：" + result.error);
                    applyBtn.disabled = false;
                }
            } catch (err) {
                applyBtn.textContent = "应用失败";
                applyBtn.style.background = "#dc2626";
                alert("网络错误：" + err.message);
                applyBtn.disabled = false;
            }
        });

        card.appendChild(applyBtn);
        container.appendChild(card);
    }
}


// ============================================================
// UI 控制
// ============================================================

function openProjectModal() {
    document.getElementById("projectModal").classList.add("show");
}


function closeProjectModal() {
    document.getElementById("projectModal").classList.remove("show");
}

function openRenameModal() {
    document.getElementById("renameModal").classList.add("show");
}


function closeRenameModal() {
    document.getElementById("renameModal").classList.remove("show");
    pendingRenameConversationId = null;
    document.getElementById("renameStatus").textContent = "";
}

async function openModelModal() {
    await loadModelOptions();
    renderModelList();
    document.getElementById("modelModal").classList.add("show");
}

function closeModelModal() {
    document.getElementById("modelModal").classList.remove("show");
    document.getElementById("modelStatus").textContent = "";
}


function renderModelList() {
    const container = document.getElementById("modelList");

    if (!container) {
        return;
    }

    container.innerHTML = "";

    if (!Array.isArray(modelOptions) || modelOptions.length === 0) {
        container.textContent = "没有可用模型列表。请检查 /api/models 是否正常返回。";
        return;
    }

    for (const group of modelOptions) {
        const groupBox = document.createElement("div");
        groupBox.className = "model-group";

        const groupTitle = document.createElement("div");
        groupTitle.className = "model-group-title";
        groupTitle.textContent = group.company || "其他模型";
        groupBox.appendChild(groupTitle);

        for (const model of group.models || []) {
            const canChat = model.chat !== false;

            const item = document.createElement("button");
            item.type = "button";
            item.className =
                "model-item" +
                (model.id === currentModel ? " active" : "") +
                (!canChat ? " disabled" : "");
            item.disabled = !canChat;

            const name = document.createElement("div");
            name.className = "model-item-name";
            name.textContent = model.name || model.id;

            const id = document.createElement("div");
            id.className = "model-item-id";
            id.textContent = model.id;

            const desc = document.createElement("div");
            desc.className = "model-item-desc";
            desc.textContent = model.description || "";

            const meta = document.createElement("div");
            meta.className = "model-item-meta";
            meta.textContent = [
                model.context ? `上下文 ${model.context}` : "",
                model.input_price ? `输入 ${model.input_price}` : "",
                model.output_price ? `输出 ${model.output_price}` : "",
                model.released ? model.released : "",
            ].filter(Boolean).join(" · ");

            if (!canChat) {
                meta.textContent = "暂不支持作为文本对话模型 · " + meta.textContent;
            }

            item.appendChild(name);
            item.appendChild(id);
            item.appendChild(desc);
            item.appendChild(meta);

            if (canChat) {
                item.addEventListener("click", async () => {
                    await selectModel(model.id, model.name || model.id);
                });
            }

            groupBox.appendChild(item);
        }

        container.appendChild(groupBox);
    }
}

async function selectModel(modelId, modelName) {
    currentModel = modelId;
    currentModelName = modelName || getModelDisplayName(modelId);

    updateModelButton();
    renderModelList();

    const status = document.getElementById("modelStatus");
    status.textContent = `已切换为：${currentModelName}`;

    if (!currentConversationId) {
        return;
    }

    const result = await postJson("/api/conversations/update", {
        conversation_id: currentConversationId,
        model: currentModel,
    });

    if (!result.ok) {
        status.textContent = "保存模型设置失败：" + result.error;
        status.classList.add("error");
        return;
    }

    status.classList.remove("error");
}

function openSuggestionPanel() {
    document.getElementById("suggestionPanel").classList.remove("collapsed");
}

function closeSuggestionPanel() {
    document.getElementById("suggestionPanel").classList.add("collapsed");
}

function updateSendButton() {
    const btn = document.getElementById("sendBtn");

    if (!btn) {
        return;
    }

    btn.disabled = isSending;
    btn.textContent = isSending ? "正在发送..." : "发送";
}


function toggleModifyMode() {
    modifyMode = !modifyMode;

    const btn = document.getElementById("modifySuggestionBtn");

    if (!btn) {
        return;
    }

    if (modifyMode) {
        btn.textContent = "生成修改建议";
        btn.classList.remove("off");
        btn.classList.add("on");
    } else {
        btn.textContent = "不用修改建议";
        btn.classList.remove("on");
        btn.classList.add("off");
    }
}


async function clearChat() {
    if (!currentConversationId) {
        alert("没有当前对话");
        return;
    }

    const ok = confirm("确认清空当前对话记录吗？");

    if (!ok) {
        return;
    }

    const result = await postJson("/api/conversations/clear", {
        conversation_id: currentConversationId,
    });

    if (!result.ok) {
        alert(result.error);
        return;
    }

    history = [];

    document.getElementById("chatMessages").innerHTML = "";
    document.getElementById("suggestionContent").innerHTML = "";
    document.getElementById("suggestionStatus").textContent = "暂无修改建议。";

    addMessage("assistant", "当前对话记录已清空。");

    await refreshConversationList();
}


// ============================================================
// 初始化与事件绑定
// ============================================================

function bindEvents() {
    document.getElementById("projectSettingsBtn").addEventListener("click", openProjectModal);
    document.getElementById("modelSettingsBtn").addEventListener("click", openModelModal);
    document.getElementById("modelModalClose").addEventListener("click", closeModelModal);

    document.getElementById("renameConversationBtn").addEventListener("click", () => {
        if (!currentConversationId) {
            showRenameStatus("当前没有选中的对话。", true);
            openRenameModal();
            return;
        }

        const conv = conversations.find(item => item.id === currentConversationId);
        const oldTitle =
            conv?.title ||
            getProjectNameFromPath(conv?.project_path || "") ||
            currentConversationId;

        renameConversation(currentConversationId, oldTitle);
    });

    document.querySelector("#projectModal .close").addEventListener("click", closeProjectModal);
    document.getElementById("renameModalClose").addEventListener("click", closeRenameModal);
    document.getElementById("cancelRenameBtn").addEventListener("click", closeRenameModal);
    document.getElementById("confirmRenameBtn").addEventListener("click", submitRenameConversation);

    document.getElementById("renameInput").addEventListener("keydown", (event) => {
        if (event.key === "Enter") {
            submitRenameConversation();
        }

        if (event.key === "Escape") {
            closeRenameModal();
        }
    });

    window.addEventListener("click", (event) => {
        if (event.target === document.getElementById("projectModal")) {
            closeProjectModal();
        }
        if (event.target === document.getElementById("renameModal")) {
            closeRenameModal();
        }
        if (event.target === document.getElementById("modelModal")) {
            closeModelModal();
        }
    });

    document.getElementById("loadProjectBtn").addEventListener("click", async () => {
        await loadProject();
        closeProjectModal();
    });

    document.getElementById("closeSuggestionPanelBtn").addEventListener("click", closeSuggestionPanel);

    document.getElementById("sendBtn").addEventListener("click", handleSend);
    document.getElementById("modifySuggestionBtn").addEventListener("click", toggleModifyMode);
    document.getElementById("clearChatBtn").addEventListener("click", clearChat);

    const newConversationBtn = document.getElementById("newConversationBtn");

    if (newConversationBtn)  newConversationBtn.addEventListener("click", createNewConversation);

    const conversationList = document.getElementById("conversationList");

    if (conversationList) {
        conversationList.addEventListener("click", handleConversationListClick);
        conversationList.addEventListener("dblclick", handleConversationListDoubleClick);
    }

    document.getElementById("messageInput").addEventListener("keydown", (event) => {
        if (event.ctrlKey && event.key === "Enter") {
            handleSend();
        }
    });
}

async function loadInitialState() {
    updateSendButton();
    updateModelButton();
    const modeBtn = document.getElementById("modifySuggestionBtn");

    if (modeBtn) {
        modeBtn.classList.add("off");
        modeBtn.textContent = "不用修改建议";
    }

    await loadModelOptions();
    await refreshConversationList();

    if (conversations.length > 0) {
        await switchConversation(conversations[0].id);
        return;
    }

    // 没有对话时，不再自动弹窗，也不强制提醒。
    // 直接静默创建一个默认对话。
    await createNewConversationSilently();
}

window.addEventListener("load", async () => {
    bindEvents();
    await loadInitialState();
});
