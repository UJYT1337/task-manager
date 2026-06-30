(function () {
    var menuBtn = document.getElementById('mobile-menu-btn');
    var backdrop = document.getElementById('sidebar-backdrop');
    var sidebar = document.getElementById('sidebar');
    var mobileNavMq = window.matchMedia(
        '(max-width: 768px) and (hover: none and pointer: coarse), (max-width: 480px)'
    );

    if (!menuBtn || !backdrop || !sidebar) return;

    function isMobileNav() {
        return mobileNavMq.matches;
    }

    function openSidebar() {
        if (!isMobileNav()) return;
        document.body.classList.add('sidebar-open');
        menuBtn.setAttribute('aria-expanded', 'true');
        backdrop.setAttribute('aria-hidden', 'false');
    }

    function closeSidebar() {
        document.body.classList.remove('sidebar-open');
        menuBtn.setAttribute('aria-expanded', 'false');
        backdrop.setAttribute('aria-hidden', 'true');
    }

    function toggleSidebar() {
        if (!isMobileNav()) return;
        if (document.body.classList.contains('sidebar-open')) {
            closeSidebar();
        } else {
            openSidebar();
        }
    }

    menuBtn.addEventListener('click', toggleSidebar);
    backdrop.addEventListener('click', closeSidebar);

    sidebar.querySelectorAll('.sidebar-nav a, .logout-form button').forEach(function (el) {
        el.addEventListener('click', function () {
            if (isMobileNav()) {
                closeSidebar();
            }
        });
    });

    document.addEventListener('keydown', function (e) {
        if (e.key === 'Escape' && document.body.classList.contains('sidebar-open')) {
            closeSidebar();
        }
    });

    function onViewportChange() {
        if (!isMobileNav()) {
            closeSidebar();
        }
    }

    window.addEventListener('resize', onViewportChange);
    if (typeof mobileNavMq.addEventListener === 'function') {
        mobileNavMq.addEventListener('change', onViewportChange);
    } else if (typeof mobileNavMq.addListener === 'function') {
        mobileNavMq.addListener(onViewportChange);
    }
})();
