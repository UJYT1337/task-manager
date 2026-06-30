document.addEventListener('DOMContentLoaded', function () {
    var ignoreScrollUntil = 0;

    function resetMenuPosition(menu) {
        menu.style.position = '';
        menu.style.left = '';
        menu.style.top = '';
        menu.style.right = '';
        menu.style.bottom = '';
        menu.style.width = '';
        menu.style.minWidth = '';
        menu.style.visibility = '';
    }

    function portalMenu(menu) {
        if (menu._portaled) return;
        menu._portalHome = {
            parent: menu.parentNode,
            next: menu.nextSibling
        };
        document.body.appendChild(menu);
        menu._portaled = true;
    }

    function unportalMenu(menu) {
        if (!menu._portaled || !menu._portalHome) return;
        var home = menu._portalHome;
        if (home.parent) {
            if (home.next && home.next.parentNode === home.parent) {
                home.parent.insertBefore(menu, home.next);
            } else {
                home.parent.appendChild(menu);
            }
        }
        menu._portaled = false;
        menu._portalHome = null;
    }

    function positionLangMenu(toggle, menu) {
        resetMenuPosition(menu);
        menu.style.position = 'fixed';
        menu.style.right = 'auto';
        menu.style.minWidth = toggle.offsetWidth + 'px';
        menu.style.width = 'max-content';
        menu.style.visibility = 'hidden';

        var margin = 8;
        var rect = toggle.getBoundingClientRect();
        var height = menu.offsetHeight;
        var width = menu.offsetWidth;
        var left = rect.left;
        var top = rect.bottom + 4;

        if (left + width > window.innerWidth - margin) {
            left = window.innerWidth - width - margin;
        }
        if (left < margin) {
            left = margin;
        }
        if (top + height > window.innerHeight - margin && rect.top - height - 4 >= margin) {
            top = rect.top - height - 4;
        }

        menu.style.left = left + 'px';
        menu.style.top = top + 'px';
        menu.style.visibility = '';
    }

    function closeAllLangMenus() {
        document.querySelectorAll('.lang-dropdown-menu').forEach(function (menu) {
            menu.classList.add('hidden');
            resetMenuPosition(menu);
            unportalMenu(menu);
        });
        document.querySelectorAll('.lang-dropdown-toggle').forEach(function (btn) {
            btn.setAttribute('aria-expanded', 'false');
        });
        document.querySelectorAll('.lang-dropdown').forEach(function (wrap) {
            wrap.classList.remove('lang-dropdown--open');
        });
    }

    document.querySelectorAll('.lang-dropdown').forEach(function (wrap) {
        var toggle = wrap.querySelector('.lang-dropdown-toggle');
        var menu = wrap.querySelector('.lang-dropdown-menu');
        var currentEl = wrap.querySelector('.lang-dropdown-current');
        var hidden = wrap.querySelector('.lang-dropdown-value');
        var form = wrap.closest('form');

        if (!toggle || !menu) return;

        menu.addEventListener('mousedown', function (e) {
            e.stopPropagation();
        });

        toggle.addEventListener('mousedown', function (e) {
            e.stopPropagation();
        });

        toggle.addEventListener('click', function (e) {
            e.stopPropagation();
            var willOpen = menu.classList.contains('hidden');
            closeAllLangMenus();
            if (willOpen) {
                ignoreScrollUntil = Date.now() + 300;
                portalMenu(menu);
                menu.classList.remove('hidden');
                toggle.setAttribute('aria-expanded', 'true');
                wrap.classList.add('lang-dropdown--open');
                positionLangMenu(toggle, menu);
            }
        });

        menu.querySelectorAll('.lang-dropdown-option').forEach(function (btn) {
            btn.addEventListener('click', function (e) {
                e.stopPropagation();
                var lang = btn.dataset.lang;
                if (!lang) return;

                if (currentEl) currentEl.textContent = btn.textContent.trim();
                if (hidden) hidden.value = lang;

                menu.querySelectorAll('.lang-dropdown-option').forEach(function (opt) {
                    opt.classList.toggle('is-active', opt.dataset.lang === lang);
                    opt.setAttribute('aria-selected', opt.dataset.lang === lang ? 'true' : 'false');
                });

                closeAllLangMenus();

                if (form && form.classList.contains('settings-lang-form')) {
                    form.submit();
                    return;
                }

                fetch('/api/language', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ lang: lang }),
                    credentials: 'same-origin',
                })
                    .then(function (r) {
                        if (r.ok) window.location.reload();
                    })
                    .catch(function () {});
            });
        });
    });

    document.addEventListener('click', function (e) {
        if (e.target.closest('.lang-dropdown') || e.target.closest('.lang-dropdown-menu')) return;
        closeAllLangMenus();
    });

    window.addEventListener('resize', closeAllLangMenus);
    window.addEventListener('scroll', function (e) {
        if (Date.now() < ignoreScrollUntil) return;
        var target = e.target;
        if (target && target.closest && target.closest('.lang-dropdown-menu')) return;
        if (document.querySelector('.lang-dropdown--open')) closeAllLangMenus();
    }, true);
});
