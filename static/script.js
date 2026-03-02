function addSlot(prefillSubject = "") {
    const slots = document.getElementById("slots");
    if (!slots) return;

    const row = document.createElement("div");
    row.className = "slot-row";
    row.innerHTML = `
        <input type="time" name="start_time[]" step="60" lang="en-GB" required>
        <input type="time" name="end_time[]" step="60" lang="en-GB" required>
        <input type="text" name="subject[]" placeholder="Subject / BREAK" value="${prefillSubject}" required>
    `;

    slots.appendChild(row);
}

function toggleSubjectDelete(chip) {
    const chips = document.querySelectorAll(".subject-chip");
    chips.forEach((item) => {
        if (item !== chip) item.classList.remove("active-delete");
    });
    chip.classList.toggle("active-delete");
}

function initThemeToggle() {
    const btn = document.getElementById("themeToggle");
    if (!btn) return;

    const root = document.documentElement;

    function syncLabel() {
        const isDark = root.getAttribute("data-theme") === "dark";
        btn.textContent = isDark ? "Light Mode" : "Dark Mode";
    }

    btn.addEventListener("click", () => {
        const isDark = root.getAttribute("data-theme") === "dark";
        if (isDark) {
            root.removeAttribute("data-theme");
            localStorage.setItem("themeMode", "light");
        } else {
            root.setAttribute("data-theme", "dark");
            localStorage.setItem("themeMode", "dark");
        }
        syncLabel();
        renderCharts();
    });

    syncLabel();
}

function initCgpaCalculator() {
    const rowsContainer = document.getElementById("cgpaRows");
    const addBtn = document.getElementById("addCgpaRowBtn");
    const calcBtn = document.getElementById("calcCgpaBtn");
    const result = document.getElementById("cgpaResult");

    if (!rowsContainer || !addBtn || !calcBtn || !result) return;

    function createRow() {
        const row = document.createElement("div");
        row.className = "cgpa-row";
        row.innerHTML = `
            <input type="number" class="cgpa-grade" min="0" max="10" step="0.01" placeholder="Grade Point (0-10)">
            <input type="number" class="cgpa-credit" min="0" step="0.5" placeholder="Credits">
        `;
        return row;
    }

    addBtn.addEventListener("click", () => {
        rowsContainer.appendChild(createRow());
    });

    calcBtn.addEventListener("click", () => {
        const rows = rowsContainer.querySelectorAll(".cgpa-row");
        let weightedSum = 0;
        let totalCredits = 0;

        rows.forEach((row) => {
            const grade = parseFloat(row.querySelector(".cgpa-grade").value || "0");
            const credit = parseFloat(row.querySelector(".cgpa-credit").value || "0");
            if (grade > 0 && credit > 0) {
                weightedSum += grade * credit;
                totalCredits += credit;
            }
        });

        if (totalCredits === 0) {
            result.textContent = "Add valid grade points and credits first.";
            return;
        }

        const cpga = weightedSum / totalCredits;
        result.textContent = `Estimated CPGA: ${cpga.toFixed(2)} / 10 (Total credits: ${totalCredits.toFixed(1)})`;
    });
}

function initSyllabusCalculator() {
    const totalInput = document.getElementById("totalUnits");
    const completedInput = document.getElementById("completedUnits");
    const targetInput = document.getElementById("targetCoverage");
    const calcBtn = document.getElementById("calcSyllabusBtn");
    const result = document.getElementById("syllabusCalcResult");

    if (!totalInput || !completedInput || !targetInput || !calcBtn || !result) return;

    calcBtn.addEventListener("click", () => {
        const total = parseFloat(totalInput.value || "0");
        const completed = parseFloat(completedInput.value || "0");
        const target = parseFloat(targetInput.value || "100");

        if (total <= 0) {
            result.textContent = "Enter a valid total syllabus units value.";
            return;
        }

        const safeCompleted = Math.max(0, Math.min(completed, total));
        const safeTarget = Math.max(1, Math.min(target, 100));

        const completedPct = (safeCompleted / total) * 100;
        const targetUnits = (safeTarget / 100) * total;
        const remainingForTarget = Math.max(0, targetUnits - safeCompleted);

        result.textContent =
            `Completed: ${completedPct.toFixed(2)}% | Remaining to reach ${safeTarget.toFixed(0)}%: ${remainingForTarget.toFixed(2)} units.`;
    });
}

function initStartSetup() {
    const setupForm = document.getElementById("setupForm");
    if (!setupForm) return;

    const subjectsCountInput = document.getElementById("subjectsCount");
    const subjectRows = document.getElementById("subjectRows");
    const testStructureContainer = document.getElementById("testStructureContainer");

    if (!subjectsCountInput || !subjectRows || !testStructureContainer) return;

    const existingSubjects = Array.isArray(window.__setupSubjects) ? window.__setupSubjects : [];
    const existingPatterns = JSON.parse(testStructureContainer.dataset.existingPatterns || "{}");

    function buildSubjectRows(count, presets = []) {
        subjectRows.innerHTML = "";
        for (let i = 0; i < count; i += 1) {
            const row = document.createElement("div");
            row.className = "cgpa-row";
            row.innerHTML = `
                <input type="text" name="subject[]" placeholder="Subject ${i + 1}" value="${presets[i] || ""}" required>
            `;
            const input = row.querySelector('input[name="subject[]"]');
            input.addEventListener("input", renderTestStructure);
            subjectRows.appendChild(row);
        }
    }

    function getCurrentSubjects() {
        return Array.from(subjectRows.querySelectorAll('input[name="subject[]"]'))
            .map((el) => el.value.trim())
            .filter(Boolean);
    }

    function renderTestsForSubject(subjectBlock, subjectName, presetTests = []) {
        const testsCountInput = subjectBlock.querySelector(".subject-tests-count");
        const rowsRoot = subjectBlock.querySelector(".subject-tests-rows");
        const count = Math.max(0, parseInt(testsCountInput.value || "0", 10));

        rowsRoot.innerHTML = "";
        for (let i = 0; i < count; i += 1) {
            const preset = presetTests[i] || {};
            const row = document.createElement("div");
            row.className = "cgpa-row triple-row";
            row.innerHTML = `
                <input type="hidden" name="pattern_subject[]" value="${subjectName}">
                <input type="text" name="pattern_test_name[]" value="${preset.test_name || ""}" placeholder="Test name (e.g., Mid-1)" required>
                <input type="number" name="pattern_max_marks[]" value="${preset.max_marks || ""}" min="1" step="1" placeholder="Max marks" required>
            `;
            rowsRoot.appendChild(row);
        }
    }

    function renderTestStructure() {
        const subjects = getCurrentSubjects();
        testStructureContainer.innerHTML = "";

        subjects.forEach((subject) => {
            const presetTests = existingPatterns[subject] || [];
            const block = document.createElement("div");
            block.className = "panel setup-subject-block";
            block.innerHTML = `
                <div class="subject-test-header">
                    <h3>${subject}</h3>
                    <input type="number" class="subject-tests-count" min="1" step="1" value="${presetTests.length || 1}" required>
                </div>
                <div class="subject-tests-rows calc-grid"></div>
            `;

            const testsCountInput = block.querySelector(".subject-tests-count");
            testsCountInput.addEventListener("input", () => {
                renderTestsForSubject(block, subject, presetTests);
            });

            renderTestsForSubject(block, subject, presetTests);
            testStructureContainer.appendChild(block);
        });
    }

    subjectsCountInput.addEventListener("change", () => {
        const count = Math.max(1, parseInt(subjectsCountInput.value || "1", 10));
        buildSubjectRows(count, existingSubjects);
        renderTestStructure();
    });

    const initialCount = Math.max(1, parseInt(subjectsCountInput.value || `${existingSubjects.length || 1}`, 10));
    subjectsCountInput.value = String(initialCount);
    buildSubjectRows(initialCount, existingSubjects);
    renderTestStructure();
}

function initMarkForms() {
    const forms = document.querySelectorAll(".mark-form");
    if (!forms.length) return;

    forms.forEach((form) => {
        const subjectSelect = form.querySelector(".mark-subject");
        const testSelect = form.querySelector(".mark-test");
        const scoreInput = form.querySelector(".mark-score");

        if (!subjectSelect || !testSelect || !scoreInput) return;

        const map = JSON.parse(form.dataset.tests || "{}");

        function syncTests() {
            const subject = subjectSelect.value;
            const tests = map[subject] || [];

            testSelect.innerHTML = '<option value="">Select Test</option>';
            tests.forEach((test) => {
                const option = document.createElement("option");
                option.value = test.test_name;
                option.textContent = `${test.test_name} (/${test.max_marks})`;
                option.dataset.maxMarks = test.max_marks;
                testSelect.appendChild(option);
            });

            scoreInput.max = tests.length ? String(tests[0].max_marks) : "100";
            scoreInput.placeholder = tests.length ? `Score (max ${tests[0].max_marks})` : "Score";
        }

        function syncScoreLimit() {
            const selected = testSelect.options[testSelect.selectedIndex];
            const max = selected && selected.dataset.maxMarks ? selected.dataset.maxMarks : "100";
            scoreInput.max = max;
            scoreInput.placeholder = `Score (max ${max})`;
        }

        subjectSelect.addEventListener("change", syncTests);
        testSelect.addEventListener("change", syncScoreLimit);

        if (subjectSelect.value) {
            syncTests();
        }
    });
}

function animateCounters() {
    const counters = document.querySelectorAll("[data-counter]");

    counters.forEach((counter) => {
        const target = parseFloat(counter.dataset.counter || "0");
        const isDecimal = target % 1 !== 0;
        const duration = 900;
        const startTime = performance.now();

        function tick(now) {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const value = target * progress;
            counter.textContent = isDecimal ? value.toFixed(2) : Math.round(value);

            if (progress < 1) {
                requestAnimationFrame(tick);
            } else {
                counter.textContent = isDecimal ? target.toFixed(2) : target;
            }
        }

        requestAnimationFrame(tick);
    });
}

function drawLineChart(canvas, points, options = {}) {
    if (!canvas || !points.length) return;

    const ctx = canvas.getContext("2d");
    const ratio = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const width = Math.max(280, rect.width || 480);
    const height = 220;

    canvas.width = width * ratio;
    canvas.height = height * ratio;
    canvas.style.height = `${height}px`;

    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);

    const padding = { top: 20, right: 16, bottom: 30, left: 30 };
    const drawWidth = width - padding.left - padding.right;
    const drawHeight = height - padding.top - padding.bottom;

    const values = points.map((p) => Number(p.value) || 0);
    const max = options.max || Math.max(...values, 100);

    ctx.strokeStyle = "rgba(159, 178, 216, 0.25)";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i += 1) {
        const y = padding.top + (drawHeight / 4) * i;
        ctx.beginPath();
        ctx.moveTo(padding.left, y);
        ctx.lineTo(width - padding.right, y);
        ctx.stroke();
    }

    const xStep = points.length > 1 ? drawWidth / (points.length - 1) : drawWidth;
    const toX = (i) => padding.left + i * xStep;
    const toY = (value) => padding.top + drawHeight - (value / max) * drawHeight;

    const gradient = ctx.createLinearGradient(0, padding.top, 0, padding.top + drawHeight);
    gradient.addColorStop(0, options.fillTop || "rgba(44, 226, 167, 0.35)");
    gradient.addColorStop(1, "rgba(44, 226, 167, 0.02)");

    ctx.beginPath();
    points.forEach((point, index) => {
        const x = toX(index);
        const y = toY(point.value);
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.lineTo(toX(points.length - 1), padding.top + drawHeight);
    ctx.lineTo(toX(0), padding.top + drawHeight);
    ctx.closePath();
    ctx.fillStyle = gradient;
    ctx.fill();

    ctx.beginPath();
    points.forEach((point, index) => {
        const x = toX(index);
        const y = toY(point.value);
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = options.lineColor || "#2ce2a7";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    points.forEach((point, index) => {
        const x = toX(index);
        const y = toY(point.value);

        ctx.beginPath();
        ctx.arc(x, y, 3.5, 0, Math.PI * 2);
        ctx.fillStyle = options.lineColor || "#2ce2a7";
        ctx.fill();

        ctx.fillStyle = "#9fb2d8";
        ctx.font = "11px Outfit";
        ctx.textAlign = "center";
        ctx.fillText(point.label || "", x, height - 10);
    });
}

function renderCharts() {
    const attendanceCanvas = document.getElementById("attendanceChart");
    const marksCanvas = document.getElementById("marksChart");
    const styles = getComputedStyle(document.documentElement);
    const accent = styles.getPropertyValue("--accent").trim() || "#2ce2a7";
    const accent2 = styles.getPropertyValue("--accent-2").trim() || "#56a6ff";

    if (attendanceCanvas) {
        const points = JSON.parse(attendanceCanvas.dataset.points || "[]");
        drawLineChart(attendanceCanvas, points, {
            lineColor: accent,
            fillTop: "rgba(102, 196, 180, 0.30)",
            max: 100,
        });
    }

    if (marksCanvas) {
        const points = JSON.parse(marksCanvas.dataset.points || "[]");
        drawLineChart(marksCanvas, points, {
            lineColor: accent2,
            fillTop: "rgba(144, 174, 233, 0.30)",
            max: 100,
        });
    }
}

function renderCalendarForMonth(calendarRoot, year, month, events) {
    const now = new Date();
    const monthStart = new Date(year, month, 1);
    const monthEnd = new Date(year, month + 1, 0);
    const startDay = (monthStart.getDay() + 6) % 7;
    const totalCells = 42;
    const dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

    const eventMap = {};
    events.forEach((event) => {
        if (!eventMap[event.date]) eventMap[event.date] = [];
        eventMap[event.date].push(event.title);
    });

    const monthLabel = monthStart.toLocaleString("en-US", {
        month: "long",
        year: "numeric",
    });
    const monthValue = `${year}-${String(month + 1).padStart(2, "0")}`;

    let html = '<div class="calendar-toolbar">';
    html += '<button type="button" class="cal-nav" data-cal-nav="prev">&#8249;</button>';
    html += `<div class="calendar-head"><strong>${monthLabel}</strong></div>`;
    html += '<button type="button" class="cal-nav" data-cal-nav="next">&#8250;</button>';
    html += "</div>";
    html += `<input type="month" class="cal-month-picker" value="${monthValue}">`;

    html += '<div class="calendar-grid labels">';
    dayNames.forEach((name) => {
        html += `<span>${name}</span>`;
    });
    html += '</div><div class="calendar-grid">';

    for (let i = 0; i < totalCells; i += 1) {
        const dayNumber = i - startDay + 1;
        const inMonth = dayNumber >= 1 && dayNumber <= monthEnd.getDate();

        if (!inMonth) {
            html += '<div class="calendar-cell muted-cell"></div>';
            continue;
        }

        const dateObj = new Date(year, month, dayNumber);
        const isoDate = `${dateObj.getFullYear()}-${String(dateObj.getMonth() + 1).padStart(2, "0")}-${String(dayNumber).padStart(2, "0")}`;
        const hasEvent = Boolean(eventMap[isoDate]);
        const isToday = dateObj.toDateString() === now.toDateString();

        html += `<div class="calendar-cell ${hasEvent ? "has-event" : ""} ${isToday ? "is-today" : ""}">`;
        html += `<span class="day-number">${dayNumber}</span>`;
        if (hasEvent) {
            html += `<span class="dot" title="${eventMap[isoDate].join(", ")}"></span>`;
        }
        html += "</div>";
    }

    html += "</div>";
    calendarRoot.innerHTML = html;
    calendarRoot.dataset.currentYear = String(year);
    calendarRoot.dataset.currentMonth = String(month);

    const prevBtn = calendarRoot.querySelector('[data-cal-nav="prev"]');
    const nextBtn = calendarRoot.querySelector('[data-cal-nav="next"]');
    const monthPicker = calendarRoot.querySelector(".cal-month-picker");

    prevBtn.addEventListener("click", () => {
        const d = new Date(year, month - 1, 1);
        renderCalendarForMonth(calendarRoot, d.getFullYear(), d.getMonth(), events);
    });
    nextBtn.addEventListener("click", () => {
        const d = new Date(year, month + 1, 1);
        renderCalendarForMonth(calendarRoot, d.getFullYear(), d.getMonth(), events);
    });
    monthPicker.addEventListener("change", (event) => {
        const raw = event.target.value;
        if (!raw) return;
        const [y, m] = raw.split("-").map((x) => parseInt(x, 10));
        if (!y || !m) return;
        renderCalendarForMonth(calendarRoot, y, m - 1, events);
    });
}

function renderImportantCalendar() {
    const calendarRoots = document.querySelectorAll(".important-calendar");
    if (!calendarRoots.length) return;

    const now = new Date();
    calendarRoots.forEach((calendarRoot) => {
        const events = JSON.parse(calendarRoot.dataset.events || "[]");
        const year = Number.parseInt(calendarRoot.dataset.currentYear || `${now.getFullYear()}`, 10);
        const month = Number.parseInt(calendarRoot.dataset.currentMonth || `${now.getMonth()}`, 10);
        renderCalendarForMonth(calendarRoot, year, month, events);
    });
}

document.addEventListener("DOMContentLoaded", () => {
    initThemeToggle();
    initCgpaCalculator();
    initSyllabusCalculator();
    initStartSetup();
    initMarkForms();
    animateCounters();
    renderCharts();
    renderImportantCalendar();
});

window.addEventListener("resize", () => {
    renderCharts();
    renderImportantCalendar();
});
