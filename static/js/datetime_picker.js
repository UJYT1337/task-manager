(function () {
    var LOCALES = {
        ru: {
            months: ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
                'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'],
            weekdays: ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'],
        },
        en: {
            months: ['January', 'February', 'March', 'April', 'May', 'June',
                'July', 'August', 'September', 'October', 'November', 'December'],
            weekdays: ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'],
        },
        uk: {
            months: ['Січень', 'Лютий', 'Березень', 'Квітень', 'Травень', 'Червень',
                'Липень', 'Серпень', 'Вересень', 'Жовтень', 'Листопад', 'Грудень'],
            weekdays: ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Нд'],
        },
        de: {
            months: ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni',
                'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'],
            weekdays: ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'],
        },
    };

    var desktopDropdownMq = window.matchMedia('(min-width: 1024px) and (hover: hover) and (pointer: fine)');
    var ignoreScrollUntil = 0;
    var ignoreCloseUntil = 0;
    var openPickerState = null;

    function pad(n) {
        return n < 10 ? '0' + n : String(n);
    }

    function useSheetLayout(root) {
        if (root && root.dataset.forceSheet === '1') return true;
        return !desktopDropdownMq.matches;
    }

    function parseValue(str) {
        if (!str) return null;
        var normalized = str.trim().replace(' ', 'T');
        var m = normalized.match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
        if (!m) return null;
        return new Date(
            parseInt(m[1], 10),
            parseInt(m[2], 10) - 1,
            parseInt(m[3], 10),
            m[4] ? parseInt(m[4], 10) : 0,
            m[5] ? parseInt(m[5], 10) : 0,
            0
        );
    }

    function toInputValue(d) {
        return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
            + 'T' + pad(d.getHours()) + ':' + pad(d.getMinutes());
    }

    function formatDisplay(d, lang) {
        var loc = lang === 'uk' ? 'uk-UA' : lang === 'de' ? 'de-DE' : lang === 'en' ? 'en-GB' : 'ru-RU';
        return d.toLocaleString(loc, {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
        });
    }

    function stopBubble(e) {
        e.stopPropagation();
    }

    function portalPopup(popup) {
        if (popup._portaled) return;
        popup._portalHome = {
            parent: popup.parentNode,
            next: popup.nextSibling
        };
        document.body.appendChild(popup);
        popup._portaled = true;
    }

    function unportalPopup(popup) {
        if (!popup._portaled || !popup._portalHome) return;
        var home = popup._portalHome;
        if (home.parent) {
            if (home.next && home.next.parentNode === home.parent) {
                home.parent.insertBefore(popup, home.next);
            } else {
                home.parent.appendChild(popup);
            }
        }
        popup._portaled = false;
        popup._portalHome = null;
    }

    function getBackdrop() {
        var el = document.getElementById('dt-picker-backdrop');
        if (!el) {
            el = document.createElement('div');
            el.id = 'dt-picker-backdrop';
            el.className = 'dt-picker-backdrop hidden';
            el.addEventListener('click', function () {
                closeAll();
            });
            document.body.appendChild(el);
        }
        return el;
    }

    function showBackdrop() {
        getBackdrop().classList.remove('hidden');
        document.body.classList.add('dt-picker-open');
    }

    function hideBackdrop() {
        var el = document.getElementById('dt-picker-backdrop');
        if (el) el.classList.add('hidden');
        document.body.classList.remove('dt-picker-open');
    }

    function viewportSize() {
        if (window.visualViewport) {
            return {
                width: window.visualViewport.width,
                height: window.visualViewport.height,
                offsetTop: window.visualViewport.offsetTop,
                offsetLeft: window.visualViewport.offsetLeft
            };
        }
        return {
            width: window.innerWidth,
            height: window.innerHeight,
            offsetTop: 0,
            offsetLeft: 0
        };
    }

    function clearPopupPosition(popup) {
        popup.style.position = '';
        popup.style.left = '';
        popup.style.right = '';
        popup.style.top = '';
        popup.style.bottom = '';
        popup.style.width = '';
        popup.style.maxHeight = '';
        popup.style.transform = '';
        popup.style.overflowY = '';
    }

    function openAsSheet(root, popup) {
        clearPopupPosition(popup);
        popup.classList.remove('dt-picker-popup--up');
        popup.classList.add('dt-picker-popup--modal');
        popup.style.position = 'fixed';
        popup.style.left = '50%';
        popup.style.top = '50%';
        popup.style.right = 'auto';
        popup.style.bottom = 'auto';
        popup.style.transform = 'translate(-50%, -50%)';
        popup.style.width = '';
        popup.style.maxHeight = '';
        showBackdrop();
    }

    function positionPopup(root, trigger, popup) {
        if (useSheetLayout(root)) {
            popup.classList.remove('dt-picker-popup--up');
            openAsSheet(root, popup);
            openPickerState = { root: root, trigger: trigger, popup: popup };
            return;
        }

        popup.classList.remove('dt-picker-popup--up', 'dt-picker-popup--modal');
        clearPopupPosition(popup);

        hideBackdrop();

        var vp = viewportSize();
        var margin = 12;
        var triggerRect = trigger.getBoundingClientRect();
        var height = popup.offsetHeight;
        var width = popup.offsetWidth;
        var left = triggerRect.left;
        var top = triggerRect.bottom + 6;

        if (left + width > vp.offsetLeft + vp.width - margin) {
            left = vp.offsetLeft + vp.width - width - margin;
        }
        if (left < vp.offsetLeft + margin) {
            left = vp.offsetLeft + margin;
        }

        if (top + height > vp.offsetTop + vp.height - margin
            && triggerRect.top - height - 6 >= vp.offsetTop + margin) {
            top = triggerRect.top - height - 6;
            popup.classList.add('dt-picker-popup--up');
        }

        popup.style.position = 'fixed';
        popup.style.left = left + 'px';
        popup.style.top = top + 'px';
        openPickerState = { root: root, trigger: trigger, popup: popup };
    }

    function resetPopupPosition(popup) {
        clearPopupPosition(popup);
        popup.style.visibility = '';
        popup.classList.remove('dt-picker-popup--up', 'dt-picker-popup--modal');
    }

    function closeAll(except) {
        document.querySelectorAll('.dt-picker-popup').forEach(function (p) {
            if (except && p === except) return;
            p.classList.add('hidden');
            resetPopupPosition(p);
            unportalPopup(p);
        });
        document.querySelectorAll('.dt-picker').forEach(function (root) {
            root.classList.remove('dt-picker--open');
        });
        document.querySelectorAll('.dt-picker-trigger').forEach(function (b) {
            b.setAttribute('aria-expanded', 'false');
        });
        hideBackdrop();
        openPickerState = null;
    }

    function repositionOpenPicker() {
        if (!openPickerState) return;
        var state = openPickerState;
        if (state.popup.classList.contains('hidden')) return;
        positionPopup(state.root, state.trigger, state.popup);
    }

    function isDocumentScrollTarget(target) {
        return target === document
            || target === document.documentElement
            || target === document.body;
    }

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('.dt-picker').forEach(function (root) {
            initPicker(root);
        });

        document.addEventListener('pointerdown', function (e) {
            if (Date.now() < ignoreCloseUntil) return;
            if (e.target.closest('.dt-picker') || e.target.closest('.dt-picker-popup')) return;
            if (e.target.id === 'dt-picker-backdrop') return;
            closeAll();
        });

        window.addEventListener('resize', function () {
            if (document.querySelector('.dt-picker--open')) {
                repositionOpenPicker();
                return;
            }
            closeAll();
        });

        if (window.visualViewport) {
            window.visualViewport.addEventListener('resize', repositionOpenPicker);
            window.visualViewport.addEventListener('scroll', repositionOpenPicker);
        }

        window.addEventListener('scroll', function (e) {
            if (Date.now() < ignoreScrollUntil) return;
            if (!document.querySelector('.dt-picker--open')) return;
            var target = e.target;
            if (!target || !target.closest) return;
            if (isDocumentScrollTarget(target)) return;
            if (target.closest('.dt-picker-popup') || target.closest('.dt-time-list')) return;
            if (target.closest('.dt-picker')) return;
            if (target.closest('.chat-messages') || target.closest('.mention-popup-body')) return;
            closeAll();
        }, true);
    });

    function initPicker(root) {
        if (root.dataset.dtInitialized === '1') return;
        root.dataset.dtInitialized = '1';

        var lang = root.dataset.lang || 'ru';
        var loc = LOCALES[lang] || LOCALES.ru;
        var placeholder = root.dataset.placeholder || '—';
        var hidden = root.querySelector('.dt-picker-value');
        var trigger = root.querySelector('.dt-picker-trigger');
        var display = root.querySelector('.dt-picker-display');
        var popup = root.querySelector('.dt-picker-popup');
        var monthLabel = root.querySelector('.dt-month-label');
        var weekdaysEl = root.querySelector('.dt-weekdays');
        var daysEl = root.querySelector('.dt-days');
        var hoursEl = root.querySelector('.dt-hours');
        var minutesEl = root.querySelector('.dt-minutes');

        if (!trigger || !popup || !display || !monthLabel || !weekdaysEl || !daysEl || !hoursEl || !minutesEl) {
            return;
        }

        var selected = parseValue(hidden ? hidden.value : '');
        var view = selected ? new Date(selected) : new Date();
        view.setDate(1);
        var pickHour = selected ? selected.getHours() : 12;
        var pickMinute = selected ? selected.getMinutes() : 0;

        popup.addEventListener('pointerdown', stopBubble);
        popup.addEventListener('mousedown', stopBubble);

        weekdaysEl.innerHTML = loc.weekdays.map(function (w) {
            return '<span class="dt-weekday">' + w + '</span>';
        }).join('');

        for (var h = 0; h < 24; h++) {
            var li = document.createElement('li');
            li.textContent = pad(h);
            li.dataset.value = h;
            if (h === pickHour) li.classList.add('is-active');
            hoursEl.appendChild(li);
        }
        for (var m = 0; m < 60; m += 1) {
            var lim = document.createElement('li');
            lim.textContent = pad(m);
            lim.dataset.value = m;
            if (m === pickMinute) lim.classList.add('is-active');
            minutesEl.appendChild(lim);
        }

        function syncDisplay() {
            if (selected) {
                display.textContent = formatDisplay(selected, lang);
                root.classList.add('dt-picker--has-value');
                if (hidden) hidden.value = toInputValue(selected);
            } else {
                display.textContent = placeholder;
                root.classList.remove('dt-picker--has-value');
                if (hidden) hidden.value = '';
            }
        }

        function renderCalendar() {
            monthLabel.textContent = loc.months[view.getMonth()] + ' ' + view.getFullYear();
            daysEl.innerHTML = '';
            var year = view.getFullYear();
            var month = view.getMonth();
            var firstDay = new Date(year, month, 1);
            var startOffset = (firstDay.getDay() + 6) % 7;
            var daysInMonth = new Date(year, month + 1, 0).getDate();
            var today = new Date();
            today.setHours(0, 0, 0, 0);

            for (var i = 0; i < startOffset; i++) {
                var empty = document.createElement('span');
                empty.className = 'dt-day dt-day--empty';
                daysEl.appendChild(empty);
            }

            for (var day = 1; day <= daysInMonth; day++) {
                (function (dayNum) {
                    var btn = document.createElement('button');
                    btn.type = 'button';
                    btn.className = 'dt-day';
                    btn.textContent = dayNum;
                    var cellDate = new Date(year, month, dayNum);
                    if (cellDate.getTime() === today.getTime()) btn.classList.add('dt-day--today');
                    if (selected
                        && selected.getFullYear() === year
                        && selected.getMonth() === month
                        && selected.getDate() === dayNum) {
                        btn.classList.add('is-selected');
                    }
                    btn.addEventListener('click', function (e) {
                        e.preventDefault();
                        e.stopPropagation();
                        selected = new Date(year, month, dayNum, pickHour, pickMinute, 0);
                        renderCalendar();
                    });
                    daysEl.appendChild(btn);
                })(day);
            }
        }

        function scrollTimeToActive(list) {
            var active = list.querySelector('.is-active');
            if (!active) return;
            var top = active.offsetTop - (list.clientHeight / 2) + (active.offsetHeight / 2);
            list.scrollTop = Math.max(0, top);
        }

        function syncTimeListActive() {
            hoursEl.querySelectorAll('li').forEach(function (li) {
                li.classList.toggle('is-active', parseInt(li.dataset.value, 10) === pickHour);
            });
            minutesEl.querySelectorAll('li').forEach(function (li) {
                li.classList.toggle('is-active', parseInt(li.dataset.value, 10) === pickMinute);
            });
        }

        function bindTimeList(list, isHour) {
            list.addEventListener('click', function (e) {
                e.stopPropagation();
                var item = e.target.closest('li');
                if (!item) return;
                list.querySelectorAll('li').forEach(function (x) { x.classList.remove('is-active'); });
                item.classList.add('is-active');
                var val = parseInt(item.dataset.value, 10);
                if (isHour) pickHour = val;
                else pickMinute = val;
                if (selected) {
                    selected.setHours(pickHour, pickMinute, 0, 0);
                }
            });
        }

        bindTimeList(hoursEl, true);
        bindTimeList(minutesEl, false);
        scrollTimeToActive(hoursEl);
        scrollTimeToActive(minutesEl);

        root.querySelector('.dt-nav-prev').addEventListener('click', function (e) {
            e.stopPropagation();
            view.setMonth(view.getMonth() - 1);
            renderCalendar();
        });
        root.querySelector('.dt-nav-next').addEventListener('click', function (e) {
            e.stopPropagation();
            view.setMonth(view.getMonth() + 1);
            renderCalendar();
        });

        root.querySelector('.dt-clear').addEventListener('click', function (e) {
            e.stopPropagation();
            selected = null;
            syncDisplay();
            renderCalendar();
            closeAll();
        });

        root.querySelector('.dt-today').addEventListener('click', function (e) {
            e.stopPropagation();
            var now = new Date();
            selected = new Date(now.getFullYear(), now.getMonth(), now.getDate(), pickHour, pickMinute, 0);
            view = new Date(selected);
            view.setDate(1);
            renderCalendar();
        });

        root.querySelector('.dt-apply').addEventListener('click', function (e) {
            e.stopPropagation();
            if (!selected) {
                var now = new Date();
                selected = new Date(now.getFullYear(), now.getMonth(), now.getDate(), pickHour, pickMinute, 0);
            } else {
                selected.setHours(pickHour, pickMinute, 0, 0);
            }
            syncDisplay();
            closeAll();
        });

        trigger.addEventListener('pointerdown', stopBubble);
        trigger.addEventListener('mousedown', stopBubble);

        trigger.addEventListener('click', function (e) {
            e.stopPropagation();
            e.preventDefault();
            var open = popup.classList.contains('hidden');
            closeAll(open ? popup : null);
            if (open) {
                ignoreCloseUntil = Date.now() + 450;
                ignoreScrollUntil = Date.now() + (useSheetLayout(root) ? 900 : 300);
                portalPopup(popup);
                popup.classList.remove('hidden');
                popup.style.visibility = 'hidden';
                root.classList.add('dt-picker--open');
                trigger.setAttribute('aria-expanded', 'true');
                if (selected) {
                    view = new Date(selected);
                    view.setDate(1);
                }
                renderCalendar();
                positionPopup(root, trigger, popup);
                requestAnimationFrame(function () {
                    positionPopup(root, trigger, popup);
                    popup.style.visibility = '';
                    scrollTimeToActive(hoursEl);
                    scrollTimeToActive(minutesEl);
                });
            }
        });

        syncDisplay();
        renderCalendar();

        root._dtSetValue = function (isoStr) {
            selected = parseValue(isoStr || '');
            if (selected) {
                pickHour = selected.getHours();
                pickMinute = selected.getMinutes();
                view = new Date(selected.getFullYear(), selected.getMonth(), 1);
            } else {
                pickHour = 12;
                pickMinute = 0;
                view = new Date();
                view.setDate(1);
            }
            syncDisplay();
            renderCalendar();
            syncTimeListActive();
            scrollTimeToActive(hoursEl);
            scrollTimeToActive(minutesEl);
        };
    }
})();
