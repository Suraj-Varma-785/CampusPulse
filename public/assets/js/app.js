/**
 * CampusPulse - Core Frontend Application Scripts
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Initialize CSRF Token from meta tag
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    window.CP_CSRF_TOKEN = csrfMeta ? csrfMeta.getAttribute('content') : '';

    // 2. Tab Navigation
    document.querySelectorAll('.tab-link').forEach(link => {
        link.addEventListener('click', function () {
            const targetId = this.getAttribute('data-tab-target');
            const parent = this.closest('.tabs-container') || document;

            parent.querySelectorAll('.tab-link').forEach(l => l.classList.remove('active'));
            parent.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));

            this.classList.add('active');
            const targetPane = document.getElementById(targetId);
            if (targetPane) {
                targetPane.classList.add('active');
            }
        });
    });

    // 3. Modal Triggers
    document.querySelectorAll('[data-modal-open]').forEach(btn => {
        btn.addEventListener('click', function () {
            const modalId = this.getAttribute('data-modal-open');
            openModal(modalId);
        });
    });

    document.querySelectorAll('[data-modal-close], .modal-backdrop').forEach(el => {
        el.addEventListener('click', function (e) {
            if (e.target === this) {
                const modal = this.closest('.modal-backdrop') || this;
                closeModal(modal.id);
            }
        });
    });

    // 4. Global Bookmark Toggle Handlers
    document.querySelectorAll('.btn-bookmark-toggle').forEach(btn => {
        btn.addEventListener('click', async function (e) {
            e.preventDefault();
            e.stopPropagation();

            const eventId = this.getAttribute('data-event-id');
            if (!eventId) return;

            try {
                const res = await fetch(window.CP_BASE_URL + '/api/bookmark-toggle.php', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': window.CP_CSRF_TOKEN
                    },
                    body: JSON.stringify({ event_id: parseInt(eventId) })
                });

                const data = await res.json();
                if (data.success) {
                    if (data.is_bookmarked) {
                        this.classList.add('saved');
                        showToast('Event saved to your bookmarks!', 'success');
                    } else {
                        this.classList.remove('saved');
                        showToast('Removed from bookmarks.', 'info');
                    }
                } else {
                    if (data.require_login) {
                        window.location.href = window.CP_BASE_URL + '/login.php';
                    } else {
                        showToast(data.error || 'Failed to update bookmark.', 'error');
                    }
                }
            } catch (err) {
                showToast('Network error while updating bookmark.', 'error');
            }
        });
    });

    // 5. Global RSVP Toggle Handlers
    document.querySelectorAll('.btn-rsvp-toggle').forEach(btn => {
        btn.addEventListener('click', async function (e) {
            e.preventDefault();
            const eventId = this.getAttribute('data-event-id');
            const action = this.getAttribute('data-rsvp-action') || 'register';

            if (!eventId) return;

            if (action === 'cancel' && !confirm('Are you sure you want to cancel your RSVP for this event?')) {
                return;
            }

            btn.disabled = true;
            const originalText = btn.innerHTML;
            btn.innerHTML = 'Updating...';

            try {
                const res = await fetch(window.CP_BASE_URL + '/api/rsvp-toggle.php', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': window.CP_CSRF_TOKEN
                    },
                    body: JSON.stringify({ event_id: parseInt(eventId), action: action })
                });

                const data = await res.json();
                if (data.success) {
                    showToast(data.message, 'success');
                    setTimeout(() => window.location.reload(), 900);
                } else {
                    btn.disabled = false;
                    btn.innerHTML = originalText;
                    if (data.require_login) {
                        window.location.href = window.CP_BASE_URL + '/login.php';
                    } else {
                        showToast(data.error || 'Registration request could not be processed.', 'error');
                    }
                }
            } catch (err) {
                btn.disabled = false;
                btn.innerHTML = originalText;
                showToast('Failed to communicate with server.', 'error');
            }
        });
    });

    // 6. Interactive Star Rating Selector
    document.querySelectorAll('.star-rating-selector').forEach(container => {
        const stars = container.querySelectorAll('.star-icon');
        const hiddenInput = container.querySelector('input[type="hidden"]');

        stars.forEach(star => {
            star.addEventListener('click', function () {
                const val = parseInt(this.getAttribute('data-rating-value'));
                if (hiddenInput) hiddenInput.value = val;
                stars.forEach(s => {
                    const sVal = parseInt(s.getAttribute('data-rating-value'));
                    s.classList.toggle('active', sVal <= val);
                });
            });
        });
    });
});

// Toast Notification Engine
function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'toast-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;

    let icon = 'ℹ️';
    if (type === 'success') icon = '✓';
    if (type === 'error') icon = '✕';
    if (type === 'warning') icon = '⚠';

    toast.innerHTML = `<span style="font-weight:bold;font-size:1.1rem;">${icon}</span><span>${escapeHtml(message)}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(8px)';
        toast.style.transition = 'all 0.25s ease';
        setTimeout(() => toast.remove(), 250);
    }, 4000);
}

// Modal Helpers
function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.add('open');
        document.body.style.overflow = 'hidden';
    }
}

function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) {
        modal.classList.remove('open');
        document.body.style.overflow = '';
    }
}

function escapeHtml(str) {
    if (!str) return '';
    return str.replace(/[&<>"']/g, function (m) {
        return {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        }[m];
    });
}
