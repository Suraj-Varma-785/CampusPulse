/**
 * CampusPulse - Manager Real-Time Rotating Attendance Controller
 * 
 * Manages 10-second cryptographic token rotations, countdown bar,
 * live QR code rendering, and real-time attendance participant refresh.
 */

(function () {
    let sessionId = null;
    let eventId = null;
    let timerInterval = null;
    let secondsLeft = 10;
    let qrInstance = null;
    let isSessionActive = true;

    document.addEventListener('DOMContentLoaded', function () {
        const dashboard = document.getElementById('attendance-live-dashboard');
        if (!dashboard) return;

        sessionId = parseInt(dashboard.getAttribute('data-session-id'));
        eventId = parseInt(dashboard.getAttribute('data-event-id'));

        if (!sessionId || !eventId) return;

        // Initialize QR code holder
        const qrContainer = document.getElementById('qr-canvas-holder');
        if (qrContainer && window.QRCode) {
            qrInstance = new QRCode(qrContainer, {
                width: 240,
                height: 240,
                colorDark: '#312e81',
                colorLight: '#ffffff'
            });
        }

        // Fetch initial code immediately
        fetchActiveCodes();

        // Bind stop session action
        const stopBtn = document.getElementById('btn-stop-session');
        if (stopBtn) {
            stopBtn.addEventListener('click', stopAttendanceSession);
        }
    });

    async function fetchActiveCodes() {
        if (!isSessionActive) return;

        try {
            const url = `${window.CP_BASE_URL}/api/attendance-token.php?session_id=${sessionId}`;
            const res = await fetch(url);
            const data = await res.json();

            if (!data.success) {
                if (data.session_stopped) {
                    handleSessionEnded();
                } else {
                    console.error('Attendance fetch error:', data.error);
                }
                return;
            }

            // Update manual code display
            const codeEl = document.getElementById('manual-code-value');
            if (codeEl) {
                codeEl.textContent = data.manual_code;
            }

            // Update QR code canvas
            if (qrInstance && data.qr_payload) {
                qrInstance.makeCode(data.qr_payload);
            }

            // Update live attendance numbers if provided
            if (data.stats) {
                updateStatsDom(data.stats);
            }

            // Set countdown timer
            secondsLeft = data.seconds_remaining || 10;
            updateCountdownUI();
            startCountdown();

        } catch (err) {
            console.error('Failed to communicate with attendance server:', err);
        }
    }

    function startCountdown() {
        if (timerInterval) clearInterval(timerInterval);

        timerInterval = setInterval(() => {
            secondsLeft--;
            updateCountdownUI();

            if (secondsLeft <= 0) {
                clearInterval(timerInterval);
                // Rotate to next code immediately!
                fetchActiveCodes();
            }
        }, 1000);
    }

    function updateCountdownUI() {
        const textEl = document.getElementById('seconds-remaining-label');
        const barEl = document.getElementById('progress-bar-fill');

        if (textEl) {
            textEl.textContent = `${secondsLeft}s`;
        }

        if (barEl) {
            const pct = Math.max(0, Math.min(100, (secondsLeft / 10) * 100));
            barEl.style.width = `${pct}%`;
            // Change color as it gets near expiry
            if (secondsLeft <= 2) {
                barEl.style.background = '#dc2626';
            } else if (secondsLeft <= 4) {
                barEl.style.background = '#d97706';
            } else {
                barEl.style.background = 'linear-gradient(90deg, #4f46e5 0%, #7c3aed 100%)';
            }
        }
    }

    function updateStatsDom(stats) {
        const checkedInEl = document.getElementById('stat-checked-in-count');
        const absentEl = document.getElementById('stat-absent-count');
        const pctEl = document.getElementById('stat-turnout-pct');

        if (checkedInEl) checkedInEl.textContent = stats.checked_in;
        if (absentEl) absentEl.textContent = stats.absent;
        if (pctEl) pctEl.textContent = `${stats.turnout_pct}%`;
    }

    async function stopAttendanceSession() {
        if (!confirm('Are you sure you want to STOP this attendance session? All active rotating QR and manual codes will be invalidated immediately.')) {
            return;
        }

        try {
            const res = await fetch(`${window.CP_BASE_URL}/api/attendance-token.php`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': window.CP_CSRF_TOKEN
                },
                body: JSON.stringify({
                    session_id: sessionId,
                    action: 'stop'
                })
            });

            const data = await res.json();
            if (data.success) {
                showToast('Attendance session stopped successfully.', 'info');
                handleSessionEnded();
                setTimeout(() => window.location.reload(), 1000);
            } else {
                showToast(data.error || 'Failed to stop session.', 'error');
            }
        } catch (err) {
            showToast('Network error while stopping session.', 'error');
        }
    }

    function handleSessionEnded() {
        isSessionActive = false;
        if (timerInterval) clearInterval(timerInterval);

        const statusBadge = document.getElementById('session-live-badge');
        if (statusBadge) {
            statusBadge.className = 'badge badge-neutral';
            statusBadge.textContent = 'Session Closed';
        }

        const codeEl = document.getElementById('manual-code-value');
        if (codeEl) codeEl.textContent = 'CLOSED';

        const qrContainer = document.getElementById('qr-canvas-holder');
        if (qrContainer) {
            qrContainer.innerHTML = '<div style="color:#64748b;font-weight:600;padding:2rem;">Session Terminated</div>';
        }
    }
})();
