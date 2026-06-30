(function () {
    var overlay;
    var messageEl;
    var okBtn;
    var cancelBtn;
    var pendingResolve;
    var labels = {};

    function ensureModal() {
        if (overlay) return;
        overlay = document.getElementById('app-confirm-overlay');
        messageEl = document.getElementById('app-confirm-message');
        okBtn = document.getElementById('app-confirm-ok');
        cancelBtn = document.getElementById('app-confirm-cancel');
        if (!overlay) return;

        labels = {
            cancel: document.body.dataset.confirmCancel || 'Cancel',
            ok: document.body.dataset.confirmOk || 'OK',
            delete: document.body.dataset.confirmDeleteBtn || document.body.dataset.confirmOk || 'OK',
        };

        cancelBtn.textContent = labels.cancel;
        okBtn.textContent = labels.ok;

        cancelBtn.addEventListener('click', function () {
            closeConfirm(false);
        });

        okBtn.addEventListener('click', function () {
            closeConfirm(true);
        });

        overlay.addEventListener('click', function (e) {
            if (e.target === overlay) closeConfirm(false);
        });

        document.addEventListener('keydown', function (e) {
            if (overlay.classList.contains('hidden')) return;
            if (e.key === 'Escape') {
                e.preventDefault();
                closeConfirm(false);
            }
            if (e.key === 'Enter') {
                e.preventDefault();
                closeConfirm(true);
            }
        });
    }

    function closeConfirm(result) {
        overlay.classList.add('hidden');
        okBtn.classList.remove('confirm-dialog-danger');
        document.body.classList.remove('confirm-open');
        if (pendingResolve) {
            pendingResolve(result);
            pendingResolve = null;
        }
    }

    function appConfirm(message, options) {
        options = options || {};
        ensureModal();
        if (!overlay) return Promise.resolve(window.confirm(message));

        messageEl.textContent = message || '?';
        cancelBtn.textContent = labels.cancel;
        okBtn.textContent = options.danger ? labels.delete : labels.ok;
        if (options.danger) okBtn.classList.add('confirm-dialog-danger');

        overlay.classList.remove('hidden');
        document.body.classList.add('confirm-open');
        cancelBtn.focus();

        return new Promise(function (resolve) {
            pendingResolve = resolve;
        });
    }

    function submitPost(action) {
        var form = document.createElement('form');
        form.method = 'POST';
        form.action = action;
        var csrf = document.createElement('input');
        csrf.type = 'hidden';
        csrf.name = 'csrf_token';
        csrf.value = window.getCsrfToken ? window.getCsrfToken() : '';
        form.appendChild(csrf);
        document.body.appendChild(form);
        form.submit();
    }

    window.appConfirm = appConfirm;

    document.addEventListener('DOMContentLoaded', function () {
        ensureModal();

        var defaultDeleteMsg = document.body.dataset.confirmDelete || 'Delete?';

        document.addEventListener('click', function (e) {
            var link = e.target.closest('.confirm-delete');
            if (!link || link.tagName !== 'A') return;
            e.preventDefault();
            var href = link.getAttribute('href');
            appConfirm(link.dataset.confirm || defaultDeleteMsg, { danger: true }).then(function (ok) {
                if (ok && href) submitPost(href);
            });
        });

        document.addEventListener('submit', function (e) {
            var form = e.target;
            if (!form || form.tagName !== 'FORM') return;
            if (form.dataset.confirmApproved === '1') {
                delete form.dataset.confirmApproved;
                return;
            }

            var submitter = e.submitter;
            var msg = (submitter && submitter.dataset.confirm)
                || form.dataset.confirm
                || (submitter && submitter.classList.contains('confirm-delete') ? defaultDeleteMsg : '');
            if (!msg) return;

            e.preventDefault();
            var danger = (submitter && submitter.dataset.confirmDanger !== undefined)
                || form.dataset.confirmDanger !== undefined
                || (submitter && submitter.classList.contains('danger'))
                || form.classList.contains('confirm-delete');

            appConfirm(msg, { danger: danger }).then(function (ok) {
                if (!ok) return;
                form.dataset.confirmApproved = '1';
                if (submitter && form.requestSubmit) form.requestSubmit(submitter);
                else form.submit();
            });
        });

        document.querySelectorAll('a[data-confirm]').forEach(function (link) {
            if (link.classList.contains('confirm-delete')) return;
            link.addEventListener('click', function (e) {
                e.preventDefault();
                var href = link.getAttribute('href');
                var danger = link.dataset.confirmDanger !== undefined;
                appConfirm(link.dataset.confirm, { danger: danger }).then(function (ok) {
                    if (ok && href) submitPost(href);
                });
            });
        });
    });
})();
