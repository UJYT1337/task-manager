(function () {
    function getCsrfToken() {
        var meta = document.querySelector('meta[name="csrf-token"]');
        return meta ? meta.getAttribute('content') : '';
    }

    window.getCsrfToken = getCsrfToken;

    var originalFetch = window.fetch;
    window.fetch = function (url, options) {
        options = options || {};
        var method = (options.method || 'GET').toUpperCase();
        if (method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS') {
            if (options.headers instanceof Headers) {
                options.headers.set('X-CSRFToken', getCsrfToken());
            } else {
                options.headers = options.headers || {};
                if (!options.headers['X-CSRFToken']) {
                    options.headers['X-CSRFToken'] = getCsrfToken();
                }
            }
        }
        return originalFetch.call(this, url, options);
    };
})();
