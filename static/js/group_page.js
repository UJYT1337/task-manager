(function () {
    function scrollToChat() {
        var chat = document.getElementById('group-chat');
        if (!chat) return;
        chat.classList.remove('chat-collapsed');
        chat.scrollIntoView({ behavior: 'smooth', block: 'start' });
        chat.classList.add('group-chat--pulse');
        window.setTimeout(function () {
            chat.classList.remove('group-chat--pulse');
        }, 1200);
        var input = document.getElementById('chat-text');
        if (input) {
            window.setTimeout(function () { input.focus(); }, 400);
        }
    }

    document.addEventListener('DOMContentLoaded', function () {
        var copyBtn = document.getElementById('copy-invite-btn');
        if (copyBtn) {
            var copiedMsg = copyBtn.dataset.copied || 'Copied';
            copyBtn.addEventListener('click', function () {
                var input = document.getElementById('invite-url');
                if (!input) return;
                navigator.clipboard.writeText(input.value);
                alert(copiedMsg);
            });
        }

        function closeMemberMenus() {
            document.querySelectorAll('.member-menu').forEach(function (m) {
                m.hidden = true;
            });
        }

        document.querySelectorAll('.member-menu-btn').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.preventDefault();
                e.stopPropagation();
                var menu = btn.nextElementSibling;
                if (!menu || !menu.classList.contains('member-menu')) return;
                var willOpen = menu.hidden;
                closeMemberMenus();
                if (willOpen) menu.hidden = false;
            });
        });

        document.addEventListener('click', function (e) {
            if (!e.target.closest('.member-menu-wrap')) closeMemberMenus();
        });

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') closeMemberMenus();
        });

        var fab = document.getElementById('group-chat-fab');
        if (fab) {
            fab.addEventListener('click', function (e) {
                e.preventDefault();
                scrollToChat();
            });
        }

        if (window.location.hash === '#group-chat') {
            window.setTimeout(scrollToChat, 300);
        }
    });
})();
