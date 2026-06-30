(function () {
    var SCROLL_KEY = 'tm-scroll-y';

    function storageKey() {
        return SCROLL_KEY + ':' + window.location.pathname + window.location.search;
    }

    document.addEventListener('DOMContentLoaded', function () {
        var saved = sessionStorage.getItem(storageKey());
        if (saved === null) return;
        sessionStorage.removeItem(storageKey());
        var y = parseInt(saved, 10);
        if (Number.isNaN(y)) return;
        requestAnimationFrame(function () {
            window.scrollTo(0, y);
            requestAnimationFrame(function () {
                window.scrollTo(0, y);
            });
        });
    });

    document.addEventListener('submit', function (e) {
        var form = e.target;
        if (!form || form.tagName !== 'FORM') return;
        if (form.classList.contains('logout-form')) return;
        sessionStorage.setItem(storageKey(), String(window.scrollY || window.pageYOffset || 0));
    }, true);
})();
