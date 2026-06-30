document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.task-search-wrap').forEach(function (wrap) {
        var toggle = wrap.querySelector('.search-toggle');
        var form = wrap.querySelector('.task-search-form');
        var input = wrap.querySelector('.task-search-input');
        if (!toggle || !form) return;

        function openSearch() {
            form.classList.remove('hidden');
            toggle.setAttribute('aria-expanded', 'true');
            if (input) input.focus();
        }

        function closeSearch() {
            if (input && input.value) return;
            if (form.querySelector('[name=status]') && form.querySelector('[name=status]').value !== 'all') return;
            form.classList.add('hidden');
            toggle.setAttribute('aria-expanded', 'false');
        }

        toggle.addEventListener('click', function () {
            if (form.classList.contains('hidden')) {
                openSearch();
            } else {
                form.classList.add('hidden');
                toggle.setAttribute('aria-expanded', 'false');
            }
        });

        if (!form.classList.contains('hidden')) {
            toggle.setAttribute('aria-expanded', 'true');
        }

        form.querySelectorAll('.task-search-select').forEach(function (sel) {
            sel.addEventListener('change', function () {
                form.submit();
            });
        });

        var debounce;
        if (input) {
            input.addEventListener('keydown', function (e) {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    form.submit();
                }
                if (e.key === 'Escape') {
                    form.classList.add('hidden');
                    toggle.setAttribute('aria-expanded', 'false');
                    input.blur();
                }
            });
            input.addEventListener('input', function () {
                clearTimeout(debounce);
                debounce = setTimeout(function () {
                    if (input.value.length >= 2 || input.value.length === 0) {
                        form.submit();
                    }
                }, 450);
            });
        }

        document.addEventListener('click', function (e) {
            if (!wrap.contains(e.target)) closeSearch();
        });
    });
});
