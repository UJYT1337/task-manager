(function () {
    var list = document.getElementById('group-task-list');
    if (!list) return;

    var groupId = list.dataset.groupId;
    var rev = list.dataset.rev || '';
    var pollTimer = null;
    var POLL_MS = 4000;

    function pollUrl() {
        var url = '/group/' + groupId + '/tasks/poll?rev=' + encodeURIComponent(rev);
        var qs = window.location.search.replace(/^\?/, '');
        if (qs) url += '&' + qs;
        return url;
    }

    function poll() {
        fetch(pollUrl(), { credentials: 'same-origin' })
            .then(function (r) {
                if (!r.ok) throw new Error('poll failed');
                return r.json();
            })
            .then(function (data) {
                if (data.chat_tasks && window.updateGroupChatTasks) {
                    window.updateGroupChatTasks(data.chat_tasks);
                }
                rev = data.rev || rev;
                list.dataset.rev = rev;
                if (!data.changed || !data.html) return;
                list.innerHTML = data.html;
            })
            .catch(function () {});
    }

    function startPolling() {
        stopPolling();
        pollTimer = setInterval(poll, POLL_MS);
    }

    function stopPolling() {
        if (pollTimer) {
            clearInterval(pollTimer);
            pollTimer = null;
        }
    }

    document.addEventListener('visibilitychange', function () {
        if (document.hidden) {
            stopPolling();
        } else {
            poll();
            startPolling();
        }
    });

    startPolling();
})();
