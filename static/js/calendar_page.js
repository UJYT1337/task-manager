(function () {
    function pad(n) {
        return n < 10 ? '0' + n : String(n);
    }

    function initCalendarPage() {
        var panel = document.getElementById('calendar-day-panel');
        if (!panel) return;

        var year = parseInt(panel.dataset.year, 10);
        var month = parseInt(panel.dataset.month, 10);
        var monthLabel = panel.dataset.monthLabel || '';
        var cells = document.querySelectorAll('.calendar-cell--day');
        var taskBlocks = document.querySelectorAll('.calendar-day-tasks');
        var heading = document.getElementById('calendar-day-heading');
        var dayInput = document.getElementById('calendar-day-input');
        var picker = document.querySelector('#calendar-add-form .dt-picker');

        if (!cells.length) return;

        function dayKey(day) {
            return year + '-' + pad(month) + '-' + pad(day);
        }

        function getPickerTimePart() {
            if (!picker) return 'T12:00';
            var hidden = picker.querySelector('.dt-picker-value');
            if (!hidden || !hidden.value) return 'T12:00';
            var normalized = hidden.value.trim().replace(' ', 'T');
            if (normalized.length >= 16 && normalized[10] === 'T') {
                return normalized.slice(10, 16);
            }
            return 'T12:00';
        }

        function setPickerDeadline(isoValue) {
            if (!picker) return;
            var hidden = picker.querySelector('.dt-picker-value');
            if (hidden) hidden.value = isoValue;
            if (typeof picker._dtSetValue === 'function') {
                picker._dtSetValue(isoValue);
            }
        }

        function selectDay(day, keepTime) {
            var timePart = keepTime ? getPickerTimePart() : 'T12:00';

            cells.forEach(function (cell) {
                var isSelected = parseInt(cell.dataset.day, 10) === day;
                cell.classList.toggle('calendar-cell--selected', isSelected);
                cell.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
            });

            taskBlocks.forEach(function (block) {
                block.hidden = parseInt(block.dataset.day, 10) !== day;
            });

            if (heading) heading.textContent = day + ' ' + monthLabel;
            if (dayInput) dayInput.value = String(day);
            setPickerDeadline(dayKey(day) + timePart);

            var url = new URL(window.location.href);
            url.searchParams.set('year', String(year));
            url.searchParams.set('month', String(month));
            url.searchParams.set('day', String(day));
            window.history.replaceState({}, '', url.toString());
        }

        cells.forEach(function (cell) {
            cell.addEventListener('click', function () {
                var day = parseInt(cell.dataset.day, 10);
                if (!day) return;
                selectDay(day, false);
            });
        });

        var form = document.getElementById('calendar-add-form');
        if (form) {
            form.addEventListener('submit', function () {
                var day = parseInt(dayInput && dayInput.value, 10);
                if (day) setPickerDeadline(dayKey(day) + getPickerTimePart());
            });
        }
    }

    window.addEventListener('load', initCalendarPage);
})();
