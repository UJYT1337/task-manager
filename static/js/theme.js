(function () {
    function applyTheme(theme) {
        if (theme !== 'light' && theme !== 'dark') theme = 'dark';
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);
        document.querySelectorAll('.theme-toggle').forEach(function (btn) {
            var isDark = theme === 'dark';
            btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
            var label = btn.querySelector('.theme-toggle-label');
            if (label) {
                label.textContent = isDark
                    ? (btn.dataset.labelDark || 'Dark')
                    : (btn.dataset.labelLight || 'Light');
            }
            var icon = btn.querySelector('.theme-toggle-icon');
            if (icon) icon.textContent = isDark ? '☀' : '☾';
        });
        syncThemePickerRadios(theme);
    }

    function syncThemePickerRadios(theme) {
        document.querySelectorAll('.theme-picker-form input[name="theme"]').forEach(function (radio) {
            radio.checked = radio.value === theme;
        });
    }

    function saveTheme(theme) {
        return fetch('/api/theme', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify({ theme: theme }),
        }).catch(function () {});
    }

    function onThemePick(theme) {
        applyTheme(theme);
        saveTheme(theme);
    }

    document.addEventListener('DOMContentLoaded', function () {
        var serverTheme = document.documentElement.getAttribute('data-theme');
        if (serverTheme) applyTheme(serverTheme);

        document.querySelectorAll('.theme-toggle').forEach(function (btn) {
            btn.addEventListener('click', function () {
                var current = document.documentElement.getAttribute('data-theme') || 'dark';
                onThemePick(current === 'dark' ? 'light' : 'dark');
            });
        });

        document.querySelectorAll('.theme-picker-form input[name="theme"]').forEach(function (radio) {
            radio.addEventListener('change', function () {
                if (this.checked) onThemePick(this.value);
            });
        });

        document.querySelectorAll('input[name="style_preset"][data-theme]').forEach(function (radio) {
            radio.addEventListener('change', function () {
                if (this.checked && this.dataset.theme) onThemePick(this.dataset.theme);
            });
        });
    });
})();
