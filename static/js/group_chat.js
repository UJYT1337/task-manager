(function () {
    const chat = document.getElementById('group-chat');
    if (!chat) return;

    const groupId = chat.dataset.groupId;
    const messagesEl = document.getElementById('chat-messages');
    const form = document.getElementById('chat-form');
    const textInput = document.getElementById('chat-text');
    const imageInput = document.getElementById('chat-image');
    const fileNameEl = document.getElementById('chat-file-name');
    const collapseBtn = document.getElementById('chat-toggle-collapse');
    const fullscreenBtn = document.getElementById('chat-toggle-fullscreen');
    const mentionBtn = document.getElementById('chat-mention-btn');
    const mentionPopup = document.getElementById('mention-popup');
    const mentionClose = document.getElementById('mention-popup-close');
    const mentionSearch = document.getElementById('mention-search');
    const mentionUsersEl = document.getElementById('mention-users');
    const mentionTasksEl = document.getElementById('mention-tasks');

    let members = [];
    let tasks = [];
    try {
        members = JSON.parse(chat.dataset.members || '[]');
        tasks = JSON.parse(chat.dataset.tasks || '[]');
    } catch (e) {
        members = [];
        tasks = [];
    }

    const tasksMap = {};
    tasks.forEach(function (t) {
        tasksMap[String(t.id)] = t;
    });

    window.updateGroupChatTasks = function (newTasks) {
        tasks = newTasks || [];
        Object.keys(tasksMap).forEach(function (k) { delete tasksMap[k]; });
        tasks.forEach(function (t) {
            tasksMap[String(t.id)] = t;
        });
    };

    let lastId = 0;
    let pollTimer = null;
    let collapsed = false;
    let fullscreen = false;
    let pastedImageFile = null;

    let i18n = {};
    try {
        i18n = JSON.parse(chat.dataset.i18n || '{}');
    } catch (e) {
        i18n = {};
    }
    const chatLocale = i18n.locale || 'ru-RU';

    function formatTime(iso) {
        if (!iso) return '';
        const d = new Date(iso);
        if (Number.isNaN(d.getTime())) return iso.slice(0, 16).replace('T', ' ');
        return d.toLocaleString(chatLocale, {
            day: '2-digit',
            month: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
        });
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    function formatMessageText(text) {
        if (!text) return '';
        const re = /(@user:[^\s]+|@task:\d+)/g;
        const parts = text.split(re);
        return parts.map(function (part) {
            if (!part) return '';
            if (part.indexOf('@user:') === 0) {
                const login = part.slice(6);
                return '<span class="chat-mention chat-mention-user" title="' + escapeHtml(i18n.memberTag || '') + '">@'
                    + escapeHtml(login) + '</span>';
            }
            if (part.indexOf('@task:') === 0) {
                const id = part.slice(6);
                const task = tasksMap[id];
                const label = task ? task.title : (i18n.taskTag || 'Task') + ' #' + id;
                const doneClass = task && task.done ? ' chat-mention-task--done' : '';
                return '<span class="chat-mention chat-mention-task' + doneClass
                    + '" title="' + escapeHtml(i18n.taskTag || '') + '">' + escapeHtml(label) + '</span>';
            }
            return escapeHtml(part);
        }).join('');
    }

    const canSend = chat.dataset.canSend === '1';

    function renderMessage(msg) {
        const div = document.createElement('div');
        div.className = 'chat-message' + (msg.own ? ' chat-message--own' : '');
        div.dataset.id = msg.id;
        div.dataset.rawText = msg.text || '';
        if (msg.created_at) div.dataset.createdAt = msg.created_at;
        if (msg.edited_at) div.dataset.editedAt = msg.edited_at;
        if (msg.image_url) div.dataset.imageUrl = msg.image_url;

        let body = '';
        if (msg.text) {
            body += '<p class="chat-text">' + formatMessageText(msg.text) + '</p>';
        }
        if (msg.image_url) {
            body += '<a href="' + msg.image_url + '" target="_blank" rel="noopener">'
                + '<img class="chat-image" src="' + msg.image_url + '" alt="' + escapeHtml(i18n.photo || '') + '"></a>';
        }

        let edited = '';
        if (msg.edited_at) {
            edited = ' <span class="chat-edited">(' + escapeHtml(i18n.edited || '') + ')</span>';
        }

        let menu = '';
        if (msg.own && canSend && msg.text) {
            menu = '<div class="chat-msg-menu-wrap">'
                + '<button type="button" class="chat-msg-menu-btn" data-id="' + msg.id + '" aria-label="Menu">'
                + '<span aria-hidden="true">⋯</span></button>'
                + '<div class="chat-msg-menu hidden" data-for="' + msg.id + '">'
                + '<button type="button" class="chat-msg-menu-item chat-msg-edit" data-id="' + msg.id + '">'
                + escapeHtml(i18n.edit || 'Edit') + '</button>'
                + '<button type="button" class="chat-msg-menu-item chat-msg-delete" data-id="' + msg.id + '">'
                + escapeHtml(i18n.delete || 'Delete') + '</button>'
                + '</div></div>';
        }

        div.innerHTML = ''
            + '<div class="chat-message-meta">'
            + '<span class="chat-author">' + escapeHtml(msg.login) + '</span>'
            + '<span class="chat-time">' + formatTime(msg.created_at) + edited + '</span>'
            + menu
            + '</div>'
            + '<div class="chat-message-body">' + body + '</div>';
        return div;
    }

    function closeAllChatMenus() {
        document.querySelectorAll('.chat-msg-menu').forEach(function (m) {
            m.classList.add('hidden');
        });
    }

    function messageFromElement(msgEl) {
        return {
            id: parseInt(msgEl.dataset.id, 10),
            login: msgEl.querySelector('.chat-author')?.textContent || '',
            text: msgEl.dataset.rawText || '',
            own: msgEl.classList.contains('chat-message--own'),
            created_at: msgEl.dataset.createdAt || '',
            edited_at: msgEl.dataset.editedAt || null,
            image_url: msgEl.dataset.imageUrl || null,
        };
    }

    function cancelInlineEdit() {
        const editing = messagesEl.querySelector('.chat-message--editing');
        if (editing && editing._editBackup) {
            editing.replaceWith(renderMessage(editing._editBackup));
        }
    }

    function startInlineEdit(id) {
        cancelInlineEdit();
        closeAllChatMenus();

        const msgEl = document.querySelector('.chat-message[data-id="' + id + '"]');
        if (!msgEl) return;

        const backup = messageFromElement(msgEl);
        msgEl._editBackup = backup;
        msgEl.classList.add('chat-message--editing');

        const menuWrap = msgEl.querySelector('.chat-msg-menu-wrap');
        if (menuWrap) menuWrap.hidden = true;

        const body = msgEl.querySelector('.chat-message-body');
        body.innerHTML = '';

        const form = document.createElement('div');
        form.className = 'chat-edit-form';

        const textarea = document.createElement('textarea');
        textarea.className = 'chat-edit-input';
        textarea.rows = 3;
        textarea.value = backup.text;

        const actions = document.createElement('div');
        actions.className = 'chat-edit-actions';

        const saveBtn = document.createElement('button');
        saveBtn.type = 'button';
        saveBtn.className = 'chat-edit-save';
        saveBtn.textContent = i18n.save || 'Save';

        const cancelBtn = document.createElement('button');
        cancelBtn.type = 'button';
        cancelBtn.className = 'chat-edit-cancel';
        cancelBtn.textContent = i18n.cancel || 'Cancel';

        actions.appendChild(saveBtn);
        actions.appendChild(cancelBtn);
        form.appendChild(textarea);
        form.appendChild(actions);
        body.appendChild(form);

        function doCancel() {
            msgEl.replaceWith(renderMessage(backup));
        }

        function doSave() {
            const text = textarea.value.trim();
            if (!text) return;
            saveBtn.disabled = true;
            cancelBtn.disabled = true;
            fetch('/group/' + groupId + '/chat/' + id + '/edit', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: text }),
                credentials: 'same-origin',
            })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.message) replaceMessage(data.message);
                    else doCancel();
                })
                .catch(function () {
                    saveBtn.disabled = false;
                    cancelBtn.disabled = false;
                });
        }

        cancelBtn.addEventListener('click', doCancel);
        saveBtn.addEventListener('click', doSave);
        textarea.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') {
                e.preventDefault();
                doCancel();
            }
            if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault();
                doSave();
            }
        });

        textarea.focus();
        textarea.setSelectionRange(textarea.value.length, textarea.value.length);
    }

    function replaceMessage(msg) {
        const old = document.querySelector('.chat-message[data-id="' + msg.id + '"]');
        if (old) {
            old.replaceWith(renderMessage(msg));
        }
    }

    messagesEl.addEventListener('click', function (e) {
        const menuBtn = e.target.closest('.chat-msg-menu-btn');
        if (menuBtn) {
            e.stopPropagation();
            const id = menuBtn.dataset.id;
            const menu = document.querySelector('.chat-msg-menu[data-for="' + id + '"]');
            if (!menu) return;
            const isOpen = !menu.classList.contains('hidden');
            closeAllChatMenus();
            if (!isOpen) menu.classList.remove('hidden');
            return;
        }

        const editBtn = e.target.closest('.chat-msg-edit');
        const deleteBtn = e.target.closest('.chat-msg-delete');
        if (editBtn) {
            closeAllChatMenus();
            startInlineEdit(editBtn.dataset.id);
            return;
        }
        if (deleteBtn) {
            closeAllChatMenus();
            const id = deleteBtn.dataset.id;
            appConfirm(i18n.deleteConfirm || 'Delete?', { danger: true }).then(function (ok) {
                if (!ok) return;
                fetch('/group/' + groupId + '/chat/' + id + '/delete', {
                    method: 'POST',
                    credentials: 'same-origin',
                })
                    .then(function (r) { return r.json(); })
                    .then(function (data) {
                        if (data.ok) {
                            const el = document.querySelector('.chat-message[data-id="' + id + '"]');
                            if (el) el.remove();
                        }
                    })
                    .catch(function () {});
            });
        }
    });

    document.addEventListener('click', function () {
        closeAllChatMenus();
    });

    function appendMessages(messages) {
        const loading = messagesEl.querySelector('.chat-loading');
        if (loading) loading.remove();

        messages.forEach(function (msg) {
            if (document.querySelector('.chat-message[data-id="' + msg.id + '"]')) return;
            messagesEl.appendChild(renderMessage(msg));
            lastId = Math.max(lastId, msg.id);
        });

        messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function fetchMessages(initial) {
        const url = initial
            ? '/group/' + groupId + '/chat/messages'
            : '/group/' + groupId + '/chat/messages?after=' + lastId;

        fetch(url, { credentials: 'same-origin' })
            .then(function (r) {
                if (!r.ok) throw new Error('load failed');
                return r.json();
            })
            .then(function (data) {
                if (data.messages && data.messages.length) {
                    appendMessages(data.messages);
                } else if (initial && !messagesEl.querySelector('.chat-message')) {
                    messagesEl.innerHTML = '<p class="chat-empty">' + escapeHtml(i18n.empty || '') + '</p>';
                }
            })
            .catch(function () {
                if (initial) {
                    messagesEl.innerHTML = '<p class="chat-empty">' + escapeHtml(i18n.loadError || '') + '</p>';
                }
            });
    }

    function startPolling() {
        stopPolling();
        if (collapsed) return;
        pollTimer = setInterval(function () {
            fetchMessages(false);
        }, 3000);
    }

    function stopPolling() {
        if (pollTimer) {
            clearInterval(pollTimer);
            pollTimer = null;
        }
    }

    /* --- @ mentions --- */

    function isCompleteMention(fragment) {
        return /^@user:[^\s@]+$/.test(fragment) || /^@task:\d+$/.test(fragment);
    }

    function stripIncompleteAt(before) {
        const match = before.match(/@([^\s@]*)$/);
        if (!match) return before;
        const fragment = match[0];
        if (isCompleteMention(fragment)) return before;
        return before.slice(0, -fragment.length);
    }

    function insertMention(text) {
        if (!textInput) return;
        const start = textInput.selectionStart || 0;
        const end = textInput.selectionEnd || 0;
        let before = textInput.value.slice(0, start);
        const after = textInput.value.slice(end);

        before = stripIncompleteAt(before);

        const needSpaceBefore = before.length > 0 && !/\s$/.test(before);
        const needSpaceAfter = after.length > 0 && !/^\s/.test(after);
        const prefix = needSpaceBefore ? ' ' : '';
        const suffix = needSpaceAfter ? ' ' : '';

        textInput.value = before + prefix + text + suffix + after;
        const pos = before.length + prefix.length + text.length + suffix.length;
        textInput.setSelectionRange(pos, pos);
        textInput.focus();
    }

    function insertUserMention(login) {
        insertMention('@user:' + login);
        closeMentionPopup();
    }

    function insertTaskMention(taskId) {
        insertMention('@task:' + taskId);
        closeMentionPopup();
    }

    function renderMentionLists(filter) {
        const q = (filter || '').trim().toLowerCase();

        if (mentionUsersEl) {
            const filtered = members.filter(function (m) {
                return !q || m.login.toLowerCase().indexOf(q) !== -1;
            });
            if (!filtered.length) {
                mentionUsersEl.innerHTML = '<li class="mention-empty">Никого не найдено</li>';
            } else {
                mentionUsersEl.innerHTML = filtered.map(function (m) {
                    return '<li><button type="button" class="mention-item mention-item-user" data-login="'
                        + m.login.replace(/"/g, '&quot;') + '"><span class="mention-item-icon">👤</span>'
                        + '<span class="mention-item-label">' + escapeHtml(m.login) + '</span></button></li>';
                }).join('');
            }
        }

        if (mentionTasksEl) {
            const filtered = tasks.filter(function (t) {
                return !q || t.title.toLowerCase().indexOf(q) !== -1;
            });
            if (!filtered.length) {
                mentionTasksEl.innerHTML = '<li class="mention-empty">'
                    + (tasks.length ? 'Ничего не найдено' : 'Задач пока нет') + '</li>';
            } else {
                mentionTasksEl.innerHTML = filtered.map(function (t) {
                    const doneMark = t.done ? ' ✓' : '';
                    return '<li><button type="button" class="mention-item mention-item-task" data-task-id="'
                        + t.id + '"><span class="mention-item-icon">📋</span>'
                        + '<span class="mention-item-label">' + escapeHtml(t.title) + doneMark + '</span></button></li>';
                }).join('');
            }
        }
    }

    function openMentionPopup() {
        if (!mentionPopup) return;
        mentionPopup.classList.remove('hidden');
        if (mentionSearch) {
            mentionSearch.value = '';
            mentionSearch.focus();
        }
        renderMentionLists('');
    }

    function closeMentionPopup() {
        if (!mentionPopup) return;
        mentionPopup.classList.add('hidden');
        if (textInput) textInput.focus();
    }

    if (mentionBtn) {
        mentionBtn.addEventListener('click', function (e) {
            e.preventDefault();
            if (mentionPopup.classList.contains('hidden')) {
                openMentionPopup();
            } else {
                closeMentionPopup();
            }
        });
    }

    if (mentionClose) {
        mentionClose.addEventListener('click', closeMentionPopup);
    }

    if (mentionSearch) {
        mentionSearch.addEventListener('input', function () {
            renderMentionLists(mentionSearch.value);
        });
    }

    if (mentionPopup) {
        mentionPopup.addEventListener('click', function (e) {
            const userBtn = e.target.closest('.mention-item-user');
            if (userBtn) {
                insertUserMention(userBtn.dataset.login);
                return;
            }
            const taskBtn = e.target.closest('.mention-item-task');
            if (taskBtn) {
                insertTaskMention(taskBtn.dataset.taskId);
            }
        });
    }

    document.addEventListener('click', function (e) {
        if (!mentionPopup || mentionPopup.classList.contains('hidden')) return;
        if (mentionPopup.contains(e.target) || e.target === mentionBtn) return;
        closeMentionPopup();
    });

    if (textInput) {
        textInput.addEventListener('keydown', function (e) {
            if (e.key === '@' && !e.ctrlKey && !e.metaKey && !e.altKey) {
                e.preventDefault();
                openMentionPopup();
            }
            if (e.key === 'Escape') {
                closeMentionPopup();
            }
        });
    }

    /* --- UI controls --- */

    collapseBtn.addEventListener('click', function () {
        collapsed = !collapsed;
        chat.classList.toggle('chat-collapsed', collapsed);
        collapseBtn.textContent = collapsed ? '▲' : '▼';
        collapseBtn.title = collapsed ? 'Развернуть' : 'Свернуть';
        closeMentionPopup();
        if (collapsed) {
            stopPolling();
        } else {
            fetchMessages(false);
            startPolling();
        }
    });

    fullscreenBtn.addEventListener('click', function () {
        fullscreen = !fullscreen;
        chat.classList.toggle('chat-fullscreen', fullscreen);
        fullscreenBtn.title = fullscreen ? 'Выйти из полноэкранного режима' : 'На весь экран';
        document.body.classList.toggle('chat-fs-open', fullscreen);
        messagesEl.scrollTop = messagesEl.scrollHeight;
    });

    function normalizeImageFile(file) {
        if (!file) return null;
        if (file.name && file.name.indexOf('.') !== -1) return file;
        const extRaw = (file.type || 'image/png').split('/')[1] || 'png';
        const ext = extRaw === 'jpeg' ? 'jpg' : extRaw.replace(/[^a-z0-9]/gi, '') || 'png';
        return new File([file], 'paste.' + ext, { type: file.type || 'image/png' });
    }

    function setChatImage(file) {
        pastedImageFile = normalizeImageFile(file);
        if (fileNameEl) {
            fileNameEl.textContent = pastedImageFile
                ? (pastedImageFile.name || i18n.pasted || 'Image')
                : '';
        }
    }

    function clearChatImage() {
        pastedImageFile = null;
        if (fileNameEl) fileNameEl.textContent = '';
        if (imageInput) imageInput.value = '';
    }

    function handleImagePaste(e) {
        if (!canSend) return;
        const items = e.clipboardData && e.clipboardData.items;
        if (!items) return;
        for (let i = 0; i < items.length; i++) {
            if (items[i].type.indexOf('image') === 0) {
                const file = items[i].getAsFile();
                if (!file) continue;
                e.preventDefault();
                setChatImage(file);
                if (imageInput) imageInput.value = '';
                return;
            }
        }
    }

    if (textInput) {
        textInput.addEventListener('paste', handleImagePaste);
    }

    if (chat) {
        chat.addEventListener('paste', handleImagePaste);
    }

    if (imageInput) {
        imageInput.addEventListener('change', function () {
            if (imageInput.files[0]) {
                setChatImage(imageInput.files[0]);
            } else if (!pastedImageFile && fileNameEl) {
                fileNameEl.textContent = '';
            }
        });
    }

    if (form) {
        form.addEventListener('submit', function (e) {
            e.preventDefault();
            closeMentionPopup();
            const fd = new FormData(form);
            if (pastedImageFile) {
                fd.set('image', pastedImageFile, pastedImageFile.name);
            }
            const btn = form.querySelector('.chat-send-btn');
            btn.disabled = true;

            fetch('/group/' + groupId + '/chat/send', {
                method: 'POST',
                body: fd,
                credentials: 'same-origin',
            })
                .then(function (r) {
                    return r.json().then(function (data) {
                        if (!r.ok) throw new Error(data.error || 'Ошибка отправки');
                        return data;
                    });
                })
                .then(function (data) {
                    const empty = messagesEl.querySelector('.chat-empty');
                    if (empty) empty.remove();
                    appendMessages([data.message]);
                    form.reset();
                    clearChatImage();
                })
                .catch(function (err) {
                    alert(err.message || 'Не удалось отправить');
                })
                .finally(function () {
                    btn.disabled = false;
                    if (textInput) textInput.focus();
                });
        });
    }

    fetchMessages(true);
    startPolling();
})();
