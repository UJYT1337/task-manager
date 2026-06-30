(function () {
    var root = document.querySelector('.pomodoro-page');
    if (!root) return;

    var display = document.getElementById('pomodoro-display');
    var modeEl = document.getElementById('pomodoro-mode');
    var cycleInfo = document.getElementById('pomodoro-cycle-info');
    var startBtn = document.getElementById('pomodoro-start');
    var resetBtn = document.getElementById('pomodoro-reset');
    var workInput = document.getElementById('pomodoro-work-min');
    var breakInput = document.getElementById('pomodoro-break-min');
    var cyclesInput = document.getElementById('pomodoro-cycles');
    var warningBox = document.getElementById('pomodoro-warning');
    var warningText = document.getElementById('pomodoro-warning-text');

    var workLabel = modeEl.dataset.work || 'Work';
    var breakLabel = modeEl.dataset.break || 'Break';
    var pauseLabel = startBtn.dataset.pause || 'Pause';
    var startLabel = startBtn.dataset.start || 'Start';

    var STORAGE_KEY = 'taskManagerTimer';

    var remaining = 0;
    var isWork = true;
    var running = false;
    var timerId = null;
    var roundsLeft = 0;
    var currentRound = 0;

    function totalRounds() { return getSettings().cycles; }

    function loadSettings() {
        try {
            var saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}');
            return {
                work: clamp(saved.work || 25, 1, 120),
                break: clamp(saved.break || 5, 1, 60),
                cycles: clamp(saved.cycles || 4, 1, 12),
            };
        } catch (e) {
            return { work: 25, break: 5, cycles: 4 };
        }
    }

    function saveSettings(s) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(s));
    }

    function clamp(n, min, max) {
        n = parseInt(n, 10);
        if (Number.isNaN(n)) return min;
        return Math.min(max, Math.max(min, n));
    }

    function getSettings() {
        return {
            work: clamp(workInput.value, 1, 120),
            break: clamp(breakInput.value, 1, 60),
            cycles: clamp(cyclesInput.value, 1, 12),
        };
    }

    function applySettingsToInputs(s) {
        workInput.value = s.work;
        breakInput.value = s.break;
        cyclesInput.value = s.cycles;
        saveSettings(s);
    }

    function workSec() { return getSettings().work * 60; }
    function breakSec() { return getSettings().break * 60; }

    function format(sec) {
        var m = Math.floor(sec / 60);
        var s = sec % 60;
        return (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
    }

    function render() {
        display.textContent = format(remaining);
        var total = totalRounds();
        var tpl = isWork
            ? (root.dataset.msgCycleWork || 'Work {current} of {total}')
            : (root.dataset.msgCycleBreak || 'Break {current} of {total}');
        var current = isWork
            ? Math.min(currentRound + 1, total)
            : Math.min(currentRound, total);
        cycleInfo.textContent = tpl
            .replace('{current}', String(current))
            .replace('{total}', String(total));
    }

    function setInputsDisabled(disabled) {
        workInput.disabled = disabled;
        breakInput.disabled = disabled;
        cyclesInput.disabled = disabled;
    }

    function stopTimer() {
        clearInterval(timerId);
        running = false;
        startBtn.textContent = startLabel;
        setInputsDisabled(false);
    }

    function startTimer() {
        timerId = setInterval(tick, 1000);
        running = true;
        startBtn.textContent = pauseLabel;
        setInputsDisabled(true);
    }

    function phaseComplete() {
        if (typeof Notification !== 'undefined' && Notification.permission === 'granted') {
            new Notification(document.title, {
                body: isWork ? (root.dataset.msgWorkDone || '') : (root.dataset.msgBreakDone || ''),
            });
        }
    }

    function sessionComplete() {
        stopTimer();
        cycleInfo.textContent = root.dataset.msgSessionDone || 'Session complete';
        checkHealth();
    }

    function tick() {
        if (remaining > 0) {
            remaining -= 1;
            render();
            return;
        }

        phaseComplete();

        if (isWork) {
            currentRound += 1;
            isWork = false;
            remaining = breakSec();
            modeEl.textContent = breakLabel;
        } else {
            roundsLeft -= 1;
            if (roundsLeft <= 0) {
                sessionComplete();
                return;
            }
            isWork = true;
            remaining = workSec();
            modeEl.textContent = workLabel;
        }
        render();
        checkHealth();
    }

    function resetSession() {
        stopTimer();
        isWork = true;
        roundsLeft = totalRounds();
        currentRound = 0;
        remaining = workSec();
        modeEl.textContent = workLabel;
        render();
        checkHealth();
    }

    function hasUnhealthySettings() {
        var s = getSettings();
        if (s.work > 50) return true;
        if (s.break < 5 && s.work >= 30) return true;
        if (s.work / Math.max(s.break, 1) > 5) return true;
        if (s.cycles < 2 && s.work >= 25) return true;
        if (running && isWork && currentRound >= 2 && roundsLeft <= 1 && s.break < 8) return true;
        return false;
    }

    function checkHealth() {
        if (!hasUnhealthySettings()) {
            warningBox.classList.add('hidden');
            return;
        }
        warningText.textContent = root.dataset.msgWarn || '';
        warningBox.classList.remove('hidden');
    }

    [workInput, breakInput, cyclesInput].forEach(function (input) {
        input.addEventListener('change', function () {
            var s = getSettings();
            applySettingsToInputs(s);
            if (!running) {
                remaining = isWork ? workSec() : breakSec();
                render();
            }
            checkHealth();
        });
    });

    startBtn.addEventListener('click', function () {
        if (running) {
            stopTimer();
        } else {
            if (remaining <= 0) remaining = isWork ? workSec() : breakSec();
            checkHealth();
            if (typeof Notification !== 'undefined' && Notification.permission === 'default') {
                Notification.requestPermission();
            }
            startTimer();
        }
    });

    resetBtn.addEventListener('click', resetSession);

    applySettingsToInputs(loadSettings());
    resetSession();
})();
