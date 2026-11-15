/**
 * CampusPulse - Student Check-In & Scanner Controller
 * 
 * Supports both live camera stream QR code capture and 10-second manual code entry.
 * Properly requests camera permission on-demand and terminates streams cleanly.
 */

(function () {
    let videoStream = null;
    let scanAnimationId = null;
    let isVerifying = false;

    document.addEventListener('DOMContentLoaded', function () {
        const checkinContainer = document.getElementById('student-checkin-wrapper');
        if (!checkinContainer) return;

        const eventId = parseInt(checkinContainer.getAttribute('data-event-id'));

        // Camera Start Button
        const startCameraBtn = document.getElementById('btn-start-camera');
        if (startCameraBtn) {
            startCameraBtn.addEventListener('click', startCameraScanner);
        }

        // Camera Stop Button
        const stopCameraBtn = document.getElementById('btn-stop-camera');
        if (stopCameraBtn) {
            stopCameraBtn.addEventListener('click', stopCameraStream);
        }

        // Manual Code Form Submission
        const manualForm = document.getElementById('form-manual-checkin');
        if (manualForm) {
            manualForm.addEventListener('submit', function (e) {
                e.preventDefault();
                const codeInput = document.getElementById('manual-attendance-code');
                const code = codeInput ? codeInput.value.trim() : '';

                if (code.length < 6) {
                    showToast('Please enter the full 6-digit attendance code.', 'warning');
                    return;
                }

                submitCheckIn(eventId, code, 'MANUAL_CODE');
            });
        }

        // Clean up media streams if user leaves page
        window.addEventListener('beforeunload', stopCameraStream);
    });

    async function startCameraScanner() {
        const video = document.getElementById('qr-video');
        const scannerBox = document.getElementById('camera-scanner-box');
        const fallbackNotice = document.getElementById('camera-error-notice');

        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            handleCameraError('Your browser does not support live camera access. Please use the 6-digit code tab below.');
            return;
        }

        try {
            if (fallbackNotice) fallbackNotice.style.display = 'none';

            videoStream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: 'environment' }
            });

            if (video) {
                video.srcObject = videoStream;
                video.setAttribute('playsinline', true);
                video.play();
                if (scannerBox) scannerBox.style.display = 'block';

                const startBtn = document.getElementById('btn-start-camera');
                if (startBtn) startBtn.style.display = 'none';

                const stopBtn = document.getElementById('btn-stop-camera');
                if (stopBtn) stopBtn.style.display = 'inline-flex';

                scanVideoFrame();
            }
        } catch (err) {
            console.error('Camera access rejected or unavailable:', err);
            handleCameraError('Camera access was denied or is unavailable on this device. Please use the 6-digit code tab below.');
        }
    }

    function stopCameraStream() {
        if (scanAnimationId) {
            cancelAnimationFrame(scanAnimationId);
            scanAnimationId = null;
        }

        if (videoStream) {
            videoStream.getTracks().forEach(track => track.stop());
            videoStream = null;
        }

        const scannerBox = document.getElementById('camera-scanner-box');
        if (scannerBox) scannerBox.style.display = 'none';

        const startBtn = document.getElementById('btn-start-camera');
        if (startBtn) startBtn.style.display = 'inline-flex';

        const stopBtn = document.getElementById('btn-stop-camera');
        if (stopBtn) stopBtn.style.display = 'none';
    }

    function handleCameraError(message) {
        stopCameraStream();
        const fallbackNotice = document.getElementById('camera-error-notice');
        if (fallbackNotice) {
            fallbackNotice.textContent = message;
            fallbackNotice.style.display = 'block';
        }
        // Auto-switch to manual tab
        const manualTabBtn = document.querySelector('[data-tab-target="tab-manual-code"]');
        if (manualTabBtn) manualTabBtn.click();
    }

    function scanVideoFrame() {
        if (!videoStream || isVerifying) return;

        const video = document.getElementById('qr-video');
        const canvas = document.getElementById('qr-canvas-hidden');

        if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA) {
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

            // In pure browser environments without WebAssembly decoders,
            // we offer instant fallback or barcode detector API if supported
            if ('BarcodeDetector' in window) {
                const barcodeDetector = new BarcodeDetector({ formats: ['qr_code'] });
                barcodeDetector.detect(video)
                    .then(barcodes => {
                        if (barcodes.length > 0) {
                            const rawToken = barcodes[0].rawValue;
                            const container = document.getElementById('student-checkin-wrapper');
                            const eventId = parseInt(container.getAttribute('data-event-id'));
                            submitCheckIn(eventId, rawToken, 'QR_SCAN');
                        }
                    })
                    .catch(() => {});
            }
        }

        scanAnimationId = requestAnimationFrame(scanVideoFrame);
    }

    async function submitCheckIn(eventId, submittedValue, method) {
        if (isVerifying) return;
        isVerifying = true;

        const submitBtn = document.getElementById('btn-submit-code');
        if (submitBtn) {
            submitBtn.disabled = true;
            submitBtn.textContent = 'Verifying...';
        }

        try {
            const res = await fetch(`${window.CP_BASE_URL}/api/checkin-verify.php`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': window.CP_CSRF_TOKEN
                },
                body: JSON.stringify({
                    event_id: eventId,
                    code: submittedValue,
                    method: method
                })
            });

            const data = await res.json();

            if (data.success) {
                stopCameraStream();
                showSuccessDom(data);
                showToast(data.message, 'success');
            } else {
                showToast(data.error || 'Verification failed.', 'error');
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.textContent = 'Verify Attendance';
                }
                isVerifying = false;
            }
        } catch (err) {
            showToast('Network error while validating check-in.', 'error');
            if (submitBtn) {
                submitBtn.disabled = false;
                submitBtn.textContent = 'Verify Attendance';
            }
            isVerifying = false;
        }
    }

    function showSuccessDom(data) {
        const cardBody = document.getElementById('checkin-form-container');
        if (cardBody) {
            cardBody.innerHTML = `
                <div style="text-align:center;padding:2.5rem 1rem;">
                    <div style="width:72px;height:72px;border-radius:50%;background:#d1fae5;color:#059669;display:flex;align-items:center;justify-content:center;margin:0 auto 1.5rem;font-size:2.2rem;font-weight:bold;">
                        ✓
                    </div>
                    <h3 style="font-size:1.4rem;font-weight:800;color:#0f172a;margin-bottom:0.5rem;">Attendance Verified!</h3>
                    <p style="color:#475569;margin-bottom:1.5rem;">Your check-in has been successfully recorded via <strong>${escapeHtml(data.method)}</strong>.</p>
                    <div style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:0.75rem;margin-bottom:2rem;font-size:0.875rem;color:#64748b;">
                        Recorded at: <strong>${escapeHtml(data.verified_at)}</strong>
                    </div>
                    <a href="${window.CP_BASE_URL}/student/dashboard.php" class="btn btn-primary">Return to Student Dashboard</a>
                </div>
            `;
        }
    }
})();
